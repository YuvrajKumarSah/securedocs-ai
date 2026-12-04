
from app.services.rag_service import generate_rag_answer


def main():

    print("\n========== SECUREDOCS AI RAG TEST ==========\n")

    questions = [
        "What is Priya's salary?",
        "How should employees protect their accounts?",
        "How many annual leaves are employees entitled to?",
        "Which department does Priya work in?",
        "What is Amit's salary",
        "Where is SecureDocs located?",
        "What are the company's core principles?",
        "What is the company's annual leave policy?"
    ]

    for question in questions:

        print("\n----------------------------------------")
        print("Question:", question)

        try:
            result = generate_rag_answer(
                user_question=question,
                top_k=5
            )

            print("\nAI Answer:")
            print(result["answer"])

            print("\nSources:")
            for source in result["sources"]:
                print(source)

            print("\nRetrieved chunk count:")
            print(len(result["retrieved_chunks"]))

            print("\nRetrieved chunks:")
            for chunk in result["retrieved_chunks"]:
                print("\nChunk ID:", chunk["chunk_id"])
                print("Metadata:", chunk["metadata"])
                print("Content:", chunk["text"])

        except Exception as error:

            print("\nError:", str(error))


if __name__ == "__main__":
    main()
