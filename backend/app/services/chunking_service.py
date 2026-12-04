
import json
from pathlib import Path
from typing import Optional

from langchain_text_splitters import RecursiveCharacterTextSplitter


# Project root: securedocs-ai/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Directory for generated chunks
CHUNKS_DIR = PROJECT_ROOT / "documents" / "chunks"

# Chunking configuration
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


# Text splitter
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    length_function=len,
    add_start_index=True
)


def _split_text_into_chunks(
    text: str,
    base_metadata: dict,
    document_id: int,
    starting_index: int
) -> list:
    """
    Split one page or Excel row into chunks
    while preserving its source metadata.
    """

    if not text or not text.strip():
        return []

    split_documents = text_splitter.create_documents(
        texts=[text],
        metadatas=[base_metadata]
    )

    chunks = []

    for split_document in split_documents:

        metadata = dict(split_document.metadata)

        start_index = metadata.pop("start_index", None)

        chunk = {
            "chunk_id": f"{document_id}_{starting_index}",
            "document_id": document_id,
            "chunk_index": starting_index,
            "text": split_document.page_content,
            "metadata": {
                **metadata,
                "start_index": start_index
            }
        }

        chunks.append(chunk)
        starting_index += 1

    return chunks


def chunk_pdf_content(
    document_id: int,
    extracted_data: dict,
    department: Optional[str] = None,
    access_metadata: Optional[dict] = None
) -> list:
    """
    Create chunks from extracted PDF pages.

    Each page is processed separately so that
    page-number metadata is never lost.
    """

    chunks = []
    chunk_index = 0

    file_name = extracted_data.get("file_name")

    for page in extracted_data.get("pages", []):

        page_number = page.get("page_number")
        page_text = page.get("text", "")

        if not page_text or not page_text.strip():
            continue

        metadata = {
            "document_id": document_id,
            "file_name": file_name,
            "source_type": "pdf",
            "page_number": page_number,
            "department": department,
            "access_metadata": access_metadata or {}
        }

        page_chunks = _split_text_into_chunks(
            text=page_text,
            base_metadata=metadata,
            document_id=document_id,
            starting_index=chunk_index
        )

        chunks.extend(page_chunks)
        chunk_index += len(page_chunks)

    return chunks


def chunk_excel_content(
    document_id: int,
    extracted_data: dict,
    department: Optional[str] = None,
    access_metadata: Optional[dict] = None
) -> list:
    """
    Create chunks from extracted Excel worksheets.

    Each non-empty Excel row is processed separately
    to preserve its worksheet name and row number.
    """

    chunks = []
    chunk_index = 0

    file_name = extracted_data.get("file_name")

    for sheet in extracted_data.get("sheets", []):

        sheet_name = sheet.get("sheet_name")

        for row in sheet.get("rows", []):

            row_number = row.get("row_number")
            row_text = row.get("text", "")


            row_values = row.get("values", {})

            row_department = row_values.get("Department")

            if row_department is None:
                row_department = row_values.get("department")

            if row_department is None:
                row_department = row.get("department")

            if row_department is None:
                row_department = row.get("Department")

            if row_department is not None:
                row_department = str(row_department).strip()


            # Case-insensitive fallback for column names
            if not row_department:
                row_department = next(
                    (
                        value
                        for key, value in row_values.items()
                        if str(key).strip().casefold() == "department"
                    ),
                    None
                )



            print("DEBUG INSIDE CHUNKING FUNCTION")
            print("row_values =", repr(row_values))
            print("row_department =", repr(row_department))
            print("department type =", type(row_department))


            if not row_department:
                print(
                    f"Skipping Excel row {row_number}: "
                    "Department is missing."
                )
                continue

            if not row_text or not row_text.strip():
                continue

            metadata = {
                "document_id": document_id,
                "file_name": file_name,
                "source_type": "xlsx",
                "sheet_name": sheet_name,
                "row_number": row_number,
                "department": row_department,
                "access_metadata": access_metadata or {}
            }

            row_chunks = _split_text_into_chunks(
                text=row_text,
                base_metadata=metadata,
                document_id=document_id,
                starting_index=chunk_index
            )

            chunks.extend(row_chunks)
            chunk_index += len(row_chunks)

    return chunks


def save_document_chunks(
    document_id: int,
    file_name: str,
    source_type: str,
    chunks: list
) -> str:
    """
    Save document chunks and metadata as JSON.
    """

    CHUNKS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        CHUNKS_DIR / f"document_{document_id}_chunks.json"
    )

    output_data = {
        "document_id": document_id,
        "file_name": file_name,
        "source_type": source_type,
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "total_chunks": len(chunks),
        "chunks": chunks
    }

    output_path.write_text(
        json.dumps(
            output_data,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )

    return str(output_path.relative_to(PROJECT_ROOT))


def chunk_and_save_document(
    document_id: int,
    extracted_data: dict,
    department: Optional[str] = None,
    access_metadata: Optional[dict] = None
) -> dict:
    """
    Identify the extracted document type,
    create chunks, and save the result.
    """

    source_type = extracted_data.get("file_type")

    if source_type == "xlsx" or "sheets" in extracted_data:

        chunks = chunk_excel_content(
            document_id=document_id,
            extracted_data=extracted_data,
            department=department,
            access_metadata=access_metadata
        )

        source_type = "xlsx"

    elif "pages" in extracted_data:

        chunks = chunk_pdf_content(
            document_id=document_id,
            extracted_data=extracted_data,
            department=department,
            access_metadata=access_metadata
        )

        source_type = "pdf"

    else:
        raise ValueError(
            "Unsupported or invalid extracted document format"
        )

    if not chunks:
        raise ValueError(
            "No extractable text is available for chunking"
        )

    file_name = extracted_data.get("file_name", "unknown")

    saved_path = save_document_chunks(
        document_id=document_id,
        file_name=file_name,
        source_type=source_type,
        chunks=chunks
    )

    return {
        "document_id": document_id,
        "file_name": file_name,
        "source_type": source_type,
        "total_chunks": len(chunks),
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "chunks_file_path": saved_path
    }


def load_document_chunks(document_id: int) -> dict:
    """
    Load previously generated chunks.
    """

    output_path = (
        CHUNKS_DIR / f"document_{document_id}_chunks.json"
    )

    if not output_path.exists():
        raise FileNotFoundError(
            "Chunks not found. Process the document first."
        )

    return json.loads(
        output_path.read_text(encoding="utf-8")
    )
