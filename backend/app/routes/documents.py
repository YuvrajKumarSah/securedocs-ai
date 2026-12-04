
from pathlib import Path
from uuid import uuid4
from io import BytesIO
import zipfile

import pymupdf as fitz
import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

import logging

logger = logging.getLogger(__name__)

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.document import Document
from app.models.user import User
from app.routes.auth import get_current_user
from app.schemas.documents import DocumentUploadResponse

from app.services.document_service import (
    extract_and_save_pdf_text,
    extract_and_save_excel_text,
    load_extracted_text
)

from app.services.chunking_service import chunk_and_save_document
from app.services.secure_retrieval_service import (
    get_allowed_document_ids,
)


from app.models.document_permission import DocumentPermission
from app.models.role import Role

from app.models.audit_log import AuditLog


from app.schemas.permissions import (
    DocumentPermissionCreate,
    DocumentPermissionResponse,
)

from app.routes.admin import require_admin

from app.services.vector_store_service import (
    index_document_chunks,
    delete_document_chunks,
)

router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)

def require_admin(current_user: User):
    if not current_user.role or current_user.role.name != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin users can manage document permissions."
        )

# Maximum upload size: 10 MB
MAX_FILE_SIZE = 10 * 1024 * 1024

# Project root: securedocs-ai/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Local upload directory
UPLOAD_DIR = PROJECT_ROOT / "documents" / "uploads"

# Extracted document text
PROCESSED_DIR = PROJECT_ROOT / "documents" / "processed"

# Generated document chunks
CHUNKS_DIR = PROJECT_ROOT / "documents" / "chunks"



def get_safe_uploaded_file_path(document: Document) -> Path:
    """
    Resolve the document's stored file path and ensure
    it points inside the project's uploads directory.
    """
    stored_path = Path(document.file_path)

    if not stored_path.is_absolute():
        stored_path = PROJECT_ROOT / stored_path

    resolved_path = stored_path.resolve()
    upload_root = UPLOAD_DIR.resolve()

    try:
        resolved_path.relative_to(upload_root)
    except ValueError:
        raise HTTPException(
            status_code=500,
            detail="Stored document file path is invalid."
        )

    if resolved_path == upload_root:
        raise HTTPException(
            status_code=500,
            detail="Stored document file path is invalid."
        )

    return resolved_path


@router.get("/")
def get_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Calculate access using the existing backend permission service.
    allowed_document_ids = get_allowed_document_ids(
        db=db,
        user=current_user,
    )

    # Fail closed: no permissions means no documents.
    if not allowed_document_ids:
        return {"documents": []}

    documents = (
        db.query(Document)
        .filter(Document.id.in_(allowed_document_ids))
        .order_by(Document.created_at.desc())
        .all()
    )

    # Return only safe document metadata.
    # Do not expose the server's file_path.
    return {
        "documents": [
            {
                "id": document.id,
                "title": document.title,
                "file_name": document.file_name,
                "file_type": document.file_type,
                "file_size": document.file_size,
                "created_at": document.created_at,
                "processing_status": document.processing_status,
            }
            for document in documents
        ]
    }


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    require_admin(current_user)

    # 1. Check filename
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required"
        )

    original_filename = Path(file.filename).name

    # 2. Identify supported file type
    extension = Path(original_filename).suffix.lower()

    supported_types = {
        ".pdf": "application/pdf",
        ".xlsx": (
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    }

    if extension not in supported_types:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and XLSX files are supported"
        )

    expected_mime_type = supported_types[extension]

    # 3. Validate MIME type
    if file.content_type != expected_mime_type:
        raise HTTPException(
            status_code=400,
            detail="Invalid MIME type for uploaded file"
        )

    # 4. Read file with a size limit
    try:
        content = await file.read(MAX_FILE_SIZE + 1)
    finally:
        await file.close()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit"
        )

    # 5. Validate actual file content
    if extension == ".pdf":

        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file content"
            )

        try:
            with fitz.open(
                stream=content,
                filetype="pdf"
            ) as pdf:

                if pdf.needs_pass:
                    raise HTTPException(
                        status_code=400,
                        detail="Password-protected PDFs are not supported"
                    )

                if pdf.page_count < 1:
                    raise HTTPException(
                        status_code=400,
                        detail="PDF must contain at least one page"
                    )

        except fitz.FileDataError:
            raise HTTPException(
                status_code=400,
                detail="The uploaded PDF is damaged or invalid"
            )

    elif extension == ".xlsx":

        workbook = None

        try:
            # XLSX files are ZIP-based workbooks
            with zipfile.ZipFile(BytesIO(content)) as archive:

                if "xl/workbook.xml" not in archive.namelist():
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid Excel workbook"
                    )

            # Validate workbook using OpenPyXL
            workbook = openpyxl.load_workbook(
                BytesIO(content),
                read_only=True,
                data_only=True
            )

            if not workbook.sheetnames:
                raise HTTPException(
                    status_code=400,
                    detail="Excel workbook contains no worksheets"
                )

        except (
            zipfile.BadZipFile,
            OSError,
            ValueError,
            InvalidFileException,
            KeyError
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid or damaged Excel file"
            )

        finally:
            if workbook is not None:
                workbook.close()

    # 6. Create a safe unique filename
    unique_filename = f"{uuid4().hex}{extension}"

    UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    file_path = UPLOAD_DIR / unique_filename

    # 7. Save file and metadata
    try:
        file_path.write_bytes(content)

        new_document = Document(
            title=Path(original_filename).stem,
            file_name=original_filename,
            file_path=str(file_path.relative_to(PROJECT_ROOT)),
            file_type=expected_mime_type,
            file_size=len(content),
            uploaded_by=current_user.id
        )

        db.add(new_document)
        db.commit()
        db.refresh(new_document)

        return new_document

    except Exception:
        db.rollback()

        logger.exception("Document upload failed")

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Document upload failed"
        )


@router.post("/{document_id}/extract")
def process_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Find the document belonging to the logged-in user
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.uploaded_by == current_user.id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    extension = Path(document.file_name).suffix.lower()

    document.processing_status = "processing"
    db.commit()

    try:
        if extension == ".pdf":

            result = extract_and_save_pdf_text(
                document_id=document.id,
                file_path=document.file_path
            )

        elif extension == ".xlsx":

            result = extract_and_save_excel_text(
                document_id=document.id,
                file_path=document.file_path
            )

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported document format"
            )

        document.processing_status = "extracted"
        db.commit()

        return {
            "message": "Document text extracted successfully",
            "document_id": document.id,
            "file_name": document.file_name,
            **result
        }

    
    except HTTPException:
        document.processing_status = "failed"
        db.commit()
        raise

    except FileNotFoundError as error:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except ValueError as error:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=500,
            detail="Document text extraction failed"
        )



@router.get("/{document_id}/extracted-text")
def get_extracted_document_text(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    document = db.query(Document).filter(
        Document.id == document_id,
        Document.uploaded_by == current_user.id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    try:
        result = load_extracted_text(document_id)

        return {
            "document_id": document.id,
            "file_name": document.file_name,
            **result
        }

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )




@router.post("/{document_id}/chunk")
def create_document_chunks(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Find the document belonging to the logged-in user
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.uploaded_by == current_user.id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    try:
        document.processing_status = "chunking"
        db.commit()
        # Load previously extracted PDF or Excel content
        extracted_data = load_extracted_text(document_id)

        # Generate and save chunks
        result = chunk_and_save_document(
            document_id=document.id,
            extracted_data=extracted_data
        )

        document.processing_status = "chunked"
        db.commit()

        return {
            "message": "Document chunking completed successfully",
            **result
        }

    except FileNotFoundError as error:
        document.processing_status = "failed"
        db.commit()
    
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except ValueError as error:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=500,
            detail="Document chunking failed"
        )



@router.post("/{document_id}/index")
def index_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only the original uploader can process this document.
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.uploaded_by == current_user.id,
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    try:
        result = index_document_chunks(document_id)

        document.processing_status = "indexed"
        db.commit()

        return result

    except FileNotFoundError as error:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except ValueError as error:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        db.rollback()

        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=500,
            detail="Document indexing failed",
        )




@router.post("/{document_id}/process-index")
def process_and_index_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only Admin can process company documents from the Admin Dashboard.
    require_admin(current_user)

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    extension = Path(document.file_name).suffix.lower()

    try:
        # Step 1: Extract document text
        document.processing_status = "processing"
        db.commit()

        if extension == ".pdf":
            extraction_result = extract_and_save_pdf_text(
                document_id=document.id,
                file_path=document.file_path,
            )

        elif extension == ".xlsx":
            extraction_result = extract_and_save_excel_text(
                document_id=document.id,
                file_path=document.file_path,
            )

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported document format",
            )

        # Do not continue if a PDF contains no extractable text.
        if (
            extension == ".pdf"
            and extraction_result.get("pages_with_text", 0) == 0
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    "No readable text was extracted from this PDF. "
                    "It may be scanned or image-based."
                ),
            )

        # Step 2: Chunk extracted text
        document.processing_status = "chunking"
        db.commit()

        extracted_data = load_extracted_text(document.id)

        chunk_result = chunk_and_save_document(
            document_id=document.id,
            extracted_data=extracted_data,
        )

        # Step 3: Add chunks to ChromaDB
        document.processing_status = "indexing"
        db.commit()

        index_result = index_document_chunks(document.id)

        # Mark complete only after indexing succeeds.
        document.processing_status = "indexed"
        db.commit()

        return {
            "message": "Document processed and indexed successfully.",
            "document_id": document.id,
            "file_name": document.file_name,
            "status": document.processing_status,
            "extraction": extraction_result,
            "chunking": chunk_result,
            "indexing": index_result,
        }

    except HTTPException:
        document.processing_status = "failed"
        db.commit()
        raise

    except FileNotFoundError as error:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except ValueError as error:
        document.processing_status = "failed"
        db.commit()

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        db.rollback()

        document.processing_status = "failed"
        db.commit()

        logger.exception(
            "Combined document processing failed for document %s",
            document_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Document processing and indexing failed.",
        )




@router.post(
    "/{document_id}/permissions",
    response_model=DocumentPermissionResponse,
    status_code=status.HTTP_201_CREATED,
)
def grant_document_permission(
    document_id: int,
    permission_data: DocumentPermissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only Admin can grant permissions.
    require_admin(current_user)

    # Check that the document exists.
    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    # Validate user target, if provided.
    if permission_data.user_id is not None:
        target_user = db.query(User).filter(
            User.id == permission_data.user_id
        ).first()

        if target_user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target user not found.",
            )

    # Validate role target, if provided.
    if permission_data.role_id is not None:
        target_role = db.query(Role).filter(
            Role.id == permission_data.role_id
        ).first()

        if target_role is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target role not found.",
            )

    # Look for an existing grant for this document and target.
    existing_query = db.query(DocumentPermission).filter(
        DocumentPermission.document_id == document_id
    )

    if permission_data.user_id is not None:
        existing_query = existing_query.filter(
            DocumentPermission.user_id == permission_data.user_id
        )
    else:
        existing_query = existing_query.filter(
            DocumentPermission.role_id == permission_data.role_id
        )

    existing_permission = existing_query.first()

    try:
        if existing_permission:
            # Update the existing grant instead of creating a duplicate.
            existing_permission.permission = permission_data.permission
            permission_record = existing_permission
        else:
            permission_record = DocumentPermission(
                document_id=document_id,
                user_id=permission_data.user_id,
                role_id=permission_data.role_id,
                permission=permission_data.permission,
            )
            db.add(permission_record)

        db.commit()
        db.refresh(permission_record)

        return permission_record

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to grant document permission.",
        )





@router.get(
    "/{document_id}/permissions",
    response_model=list[DocumentPermissionResponse],
)
def list_document_permissions(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    permissions = db.query(DocumentPermission).filter(
        DocumentPermission.document_id == document_id
    ).all()

    return permissions    





@router.delete(
    "/{document_id}/permissions/{permission_id}",
    status_code=status.HTTP_200_OK,
)
def revoke_document_permission(
    document_id: int,
    permission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)

    permission_record = db.query(DocumentPermission).filter(
        DocumentPermission.id == permission_id,
        DocumentPermission.document_id == document_id,
    ).first()

    if permission_record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission grant not found for this document.",
        )

    try:
        db.delete(permission_record)
        db.commit()

        return {
            "message": "Document permission revoked successfully.",
            "document_id": document_id,
            "permission_id": permission_id,
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to revoke document permission.",
        )



    
@router.delete(
    "/{document_id}",
    status_code=status.HTTP_200_OK,
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Step 1: Only Admin can delete documents.
    require_admin(current_user)

    # Step 2: Find the document.
    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    # Save document details before deleting the database record.
    stored_document_id = document.id
    file_name = document.file_name

    # Step 3: Get the safely resolved original file path.
    uploaded_file_path = get_safe_uploaded_file_path(document)

    # Step 4: Define extracted text and chunk file paths.
    extracted_text_path = (
        PROCESSED_DIR / f"document_{document_id}.json"
    )

    chunks_path = (
        CHUNKS_DIR / f"document_{document_id}_chunks.json"
    )

    try:
        # Step A: Remove vector chunks first.
        vector_result = delete_document_chunks(
            document_id=document_id
        )

        # Step B: Remove extracted text.
        extracted_text_path.unlink(missing_ok=True)

        # Step C: Remove generated chunks.
        chunks_path.unlink(missing_ok=True)

        # Step D: Remove the original uploaded file.
        uploaded_file_path.unlink(missing_ok=True)

        # Step E: Remove document permission records.
        db.query(DocumentPermission).filter(
            DocumentPermission.document_id == stored_document_id
        ).delete(
            synchronize_session=False
        )

        # Step F: Add the document deletion audit record.
        db.add(
            AuditLog(
                user_id=current_user.id,
                action="document_deleted",
                resource=f"document:{stored_document_id}",
                details=f"Deleted document: {file_name}",
            )
        )

        # Step G: Remove PostgreSQL document metadata.
        db.delete(document)

        # Commit database changes together.
        db.commit()

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Document deletion failed for document %s",
            document_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Document deletion was incomplete. "
                "Please retry the deletion."
            ),
        )

    return {
        "message": "Document deleted successfully.",
        "document_id": document_id,
        "file_name": file_name,
        "deleted_chunks": vector_result["deleted_chunks"],
    }
