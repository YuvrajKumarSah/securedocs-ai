
import json
from pathlib import Path

import pymupdf as fitz


import pandas as pd
from datetime import date, datetime


# Project root: securedocs-ai/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Folder for extracted document text
PROCESSED_DIR = PROJECT_ROOT / "documents" / "processed"


def extract_pdf_text(file_path: str) -> dict:
    """
    Extract text from every page of a PDF.

    Preserves page numbers and identifies pages
    where no readable text was extracted.
    """

    pdf_path = Path(file_path)

    # Resolve relative paths from the project root
    if not pdf_path.is_absolute():
        pdf_path = PROJECT_ROOT / pdf_path

    pdf_path = pdf_path.resolve()

    # Ensure the PDF belongs to this project
    try:
        pdf_path.relative_to(PROJECT_ROOT.resolve())
    except ValueError:
        raise ValueError("Invalid PDF file path")

    if not pdf_path.exists():
        raise FileNotFoundError("PDF file not found")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files can be processed")

    pages = []

    try:
        with fitz.open(pdf_path) as document:

            if document.needs_pass:
                raise ValueError(
                    "Password-protected PDFs are not supported"
                )

            if document.page_count == 0:
                raise ValueError("PDF contains no pages")

            for page_number, page in enumerate(document, start=1):

                extracted_text = page.get_text("text").strip()

                image_count = len(page.get_images(full=True))

                if extracted_text:
                    page_status = "text_extracted"

                elif image_count > 0:
                    page_status = "possible_scanned_or_image_based"

                else:
                    page_status = "no_text_found"

                pages.append({
                    "page_number": page_number,
                    "text": extracted_text,
                    "has_text": bool(extracted_text),
                    "image_count": image_count,
                    "status": page_status
                })

    except (fitz.FileDataError, fitz.EmptyFileError) as error:
        raise ValueError(
            "The PDF is damaged or cannot be opened"
        ) from error

    total_pages = len(pages)

    pages_with_text = sum(
        1 for page in pages if page["has_text"]
    )

    if pages_with_text == total_pages:
        extraction_status = "completed"

    elif pages_with_text > 0:
        extraction_status = "partial"

    else:
        extraction_status = "no_extractable_text"

    return {
        "file_name": pdf_path.name,
        "total_pages": total_pages,
        "pages_with_text": pages_with_text,
        "extraction_status": extraction_status,
        "pages": pages
    }


def save_extracted_text(
    document_id: int,
    extracted_data: dict
) -> str:
    """
    Save extracted PDF text as a JSON file.
    """

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = PROCESSED_DIR / f"document_{document_id}.json"

    output_path.write_text(
        json.dumps(
            extracted_data,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )

    return str(output_path.relative_to(PROJECT_ROOT))


def load_extracted_text(document_id: int) -> dict:
    """
    Load previously extracted PDF text.
    """

    output_path = (
        PROCESSED_DIR / f"document_{document_id}.json"
    )

    if not output_path.exists():
        raise FileNotFoundError(
            "Extracted text is not available. Process the PDF first."
        )

    return json.loads(
        output_path.read_text(encoding="utf-8")
    )


def extract_and_save_pdf_text(
    document_id: int,
    file_path: str
) -> dict:
    """
    Extract PDF text and save the result.
    """

    extracted_data = extract_pdf_text(file_path)

    saved_path = save_extracted_text(
        document_id,
        extracted_data
    )

    extracted_data["extracted_file_path"] = saved_path

    return extracted_data



def _clean_excel_value(value):
    """
    Convert Excel cell values into readable strings.
    """

    if pd.isna(value):
        return ""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    return str(value).strip()


def extract_excel_text(file_path: str) -> dict:
    """
    Extract worksheet names, columns, rows,
    and readable text from an Excel workbook.
    """

    excel_path = Path(file_path)

    if not excel_path.is_absolute():
        excel_path = PROJECT_ROOT / excel_path

    excel_path = excel_path.resolve()

    try:
        excel_path.relative_to(PROJECT_ROOT.resolve())
    except ValueError:
        raise ValueError("Invalid Excel file path")

    if not excel_path.exists():
        raise FileNotFoundError("Excel file not found")

    if excel_path.suffix.lower() != ".xlsx":
        raise ValueError("Only XLSX files are supported")

    sheets = []

    try:
        with pd.ExcelFile(
            excel_path,
            engine="openpyxl"
        ) as workbook:

            worksheet_names = workbook.sheet_names

            for sheet_name in worksheet_names:

                df = pd.read_excel(
                    workbook,
                    sheet_name=sheet_name,
                    header=None,
                    dtype=object
                )

                # Find the first non-empty row to use as headers
                header_index = None

                for index, row in df.iterrows():
                    if any(
                        _clean_excel_value(value)
                        for value in row.tolist()
                    ):
                        header_index = index
                        break

                # Handle a completely empty worksheet
                if header_index is None:
                    sheets.append({
                        "sheet_name": sheet_name,
                        "total_rows": 0,
                        "total_columns": 0,
                        "columns": [],
                        "rows": [],
                        "extracted_text": ""
                    })
                    continue

                header_values = df.iloc[
                    header_index
                ].tolist()

                columns = []

                for column_index, value in enumerate(
                    header_values,
                    start=1
                ):
                    column_name = _clean_excel_value(value)

                    if not column_name:
                        column_name = f"Column_{column_index}"

                    columns.append(column_name)

                extracted_rows = []
                text_blocks = []

                # Process data rows after the header
                for row_index in range(
                    header_index + 1,
                    len(df)
                ):

                    values = df.iloc[row_index].tolist()

                    row_data = {}
                    text_lines = []

                    for column_index, column_name in enumerate(
                        columns
                    ):

                        value = (
                            values[column_index]
                            if column_index < len(values)
                            else None
                        )

                        cleaned_value = _clean_excel_value(value)

                        if cleaned_value:
                            row_data[column_name] = cleaned_value

                            text_lines.append(
                                f"{column_name}: {cleaned_value}"
                            )

                    # Ignore completely empty rows
                    if not row_data:
                        continue

                    # Excel rows are numbered starting at 1
                    excel_row_number = row_index + 1

                    row_text = (
                        f"Sheet: {sheet_name}\n\n"
                        f"Row {excel_row_number}:\n"
                        + "\n".join(text_lines)
                    )

                    # Extract department from the actual Excel row
                    department_value = next(
                        (
                            value
                            for key, value in row_data.items()
                            if key.strip().casefold() == "department"
                        ),
                        None
                    )

                    extracted_rows.append({
                        "row_number": excel_row_number,
                        "values": row_data,
                        "department": department_value,
                        "text": row_text
                    })

                    text_blocks.append(row_text)

                sheets.append({
                    "sheet_name": sheet_name,
                    "total_rows": len(extracted_rows),
                    "total_columns": len(columns),
                    "columns": columns,
                    "rows": extracted_rows,
                    "extracted_text": "\n\n".join(text_blocks)
                })

    except (ValueError, FileNotFoundError):
        raise

    except Exception as error:
        raise ValueError(
            "The Excel workbook is damaged or cannot be read"
        ) from error

    total_rows = sum(
        sheet["total_rows"] for sheet in sheets
    )

    return {
        "file_name": excel_path.name,
        "file_type": "xlsx",
        "total_sheets": len(sheets),
        "total_rows": total_rows,
        "sheets": sheets
    }


def extract_and_save_excel_text(
    document_id: int,
    file_path: str
) -> dict:
    """
    Extract Excel workbook content and save it as JSON.
    """

    extracted_data = extract_excel_text(file_path)

    saved_path = save_extracted_text(
        document_id,
        extracted_data
    )

    extracted_data["extracted_file_path"] = saved_path

    return extracted_data
