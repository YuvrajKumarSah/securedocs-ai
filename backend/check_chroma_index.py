
import chromadb

# Replace this with the actual path from your ChromaDB config
CHROMA_DIR = "../chroma_db"

# Replace this with the actual collection name from your code
COLLECTION_NAME = "company_documents"

client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = client.get_collection(name=COLLECTION_NAME)

print("Collection:", COLLECTION_NAME)
print("Total Chroma records:", collection.count())

# Read stored metadata and IDs
results = collection.get(include=["metadatas"])

ids = results["ids"]
metadatas = results["metadatas"]

for target_id in [4, 5, 7]:
    matching = []

    for chroma_id, metadata in zip(ids, metadatas):
        stored_id = metadata.get("document_id")

        if stored_id == target_id or stored_id == str(target_id):
            matching.append((chroma_id, metadata))

    print(f"\nDocument ID {target_id}")
    print("Matching Chroma chunks:", len(matching))

    for chroma_id, metadata in matching[:5]:
        print("Chroma ID:", chroma_id)
        print("Metadata:", metadata)
