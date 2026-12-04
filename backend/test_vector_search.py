
from app.services.vector_store_service import (
    index_document_chunks,
    search_similar_chunks
)


def main():

    print("\n========== DOCUMENT INDEXING ==========\n")

    # Document 4: Excel workbook
    excel_result = index_document_chunks(4)
    print("Excel indexing:")
    print(excel_result)

    # Document 5: PDF handbook
    pdf_result = index_document_chunks(5)
    print("\nPDF indexing:")
    print(pdf_result)

    print("\n========== SEMANTIC SEARCH ==========\n")

    # Test 1: Excel search
    excel_query = "What is Priya's salary?"

    print("Query:", excel_query)

    excel_results = search_similar_chunks(
        query=excel_query,
        top_k=3
    )

    for result in excel_results:
        print("\nChunk ID:", result["chunk_id"])
        print("Text:", result["text"])
        print("Metadata:", result["metadata"])
        print("Distance:", result["distance"])

    # Test 2: PDF search
    pdf_query = "How should employees protect their accounts?"

    print("\n\nQuery:", pdf_query)

    pdf_results = search_similar_chunks(
        query=pdf_query,
        top_k=3
    )

    for result in pdf_results:
        print("\nChunk ID:", result["chunk_id"])
        print("Text:", result["text"])
        print("Metadata:", result["metadata"])
        print("Distance:", result["distance"])


if __name__ == "__main__":
    main()
