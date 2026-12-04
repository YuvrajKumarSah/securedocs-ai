
from functools import lru_cache
from pathlib import Path
import re

import chromadb
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi

from app.services.chunking_service import load_document_chunks


# Project root: securedocs-ai/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Persistent ChromaDB storage
CHROMA_DIR = PROJECT_ROOT / "chroma_db"

# Embedding model
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# ChromaDB collection
COLLECTION_NAME = "company_documents"


@lru_cache(maxsize=1)
def get_embedding_model():
    """
    Load the embedding model once.
    CPU is used initially for compatibility.
    """

    return SentenceTransformer(
        MODEL_NAME,
        device="cpu"
    )


@lru_cache(maxsize=1)
def get_chroma_client():
    """
    Create a persistent ChromaDB client.
    """

    CHROMA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    return chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )


def get_collection():
    """
    Get or create the company document collection.
    """

    client = get_chroma_client()

    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine"
        }
    )



def delete_document_chunks(document_id: int) -> dict:
    """
    Delete all ChromaDB chunks belonging to one document.

    Uses document_id metadata, not chunk IDs, because
    a document may contain many chunks.
    """

    collection = get_collection()

    # Find existing chunks for this document.
    existing = collection.get(
        where={
            "document_id": int(document_id)
        },
        include=["metadatas"]
    )

    deleted_count = len(existing.get("ids", []))

    # Delete only this document's chunks.
    collection.delete(
        where={
            "document_id": int(document_id)
        }
    )

    # Verify that no chunks remain.
    remaining = collection.get(
        where={
            "document_id": int(document_id)
        },
        include=["metadatas"]
    )

    if remaining.get("ids"):
        raise RuntimeError(
            f"Failed to remove all vector chunks "
            f"for document {document_id}"
        )

    return {
        "document_id": document_id,
        "deleted_chunks": deleted_count,
        "message": "Document vector chunks deleted."
    }




def prepare_chroma_metadata(metadata: dict) -> dict:
    """
    ChromaDB metadata supports scalar values.
    Exclude None values and nested dictionaries/lists.
    """

    clean_metadata = {}

    for key, value in metadata.items():

        if value is None:
            continue

        if isinstance(value, (str, int, float, bool)):
            clean_metadata[key] = value

    return clean_metadata



def index_document_chunks(document_id: int) -> dict:
    """
    Load existing JSON chunks, generate embeddings,
    and store them in ChromaDB.
    """

    # Load existing chunks
    document_data = load_document_chunks(document_id)

    chunks = document_data.get("chunks", [])

    if not chunks:
        raise ValueError(
            "No chunks found for this document."
        )

    # Extract chunk text
    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    # Generate embeddings for all chunks
    model = get_embedding_model()

    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=True
    ).tolist()

    # Prepare all ChromaDB records
    ids = []
    metadatas = []

    for chunk in chunks:

        ids.append(str(chunk["chunk_id"]))

        metadata = prepare_chroma_metadata(
            chunk.get("metadata", {})
        )

        # Include chunk-level information
        metadata["document_id"] = document_id
        metadata["chunk_index"] = chunk["chunk_index"]

        metadatas.append(metadata)

    # Verify that all records are aligned
    if not (
        len(ids) == len(embeddings)
        == len(texts) == len(metadatas)
    ):
        raise ValueError(
            "Mismatch between ChromaDB record lengths."
        )

    # Connect to ChromaDB ONCE, after preparing all records
    collection = get_collection()

    # Get existing chunks for this document
    existing_records = collection.get(
        where={
            "document_id": int(document_id)
        },
        include=["metadatas"]
    )

    existing_ids = set(
        existing_records.get("ids", [])
    )

    new_ids = set(ids)

    # Insert or update all chunks together
    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=texts,
        metadatas=metadatas
    )

    # Remove old chunks that no longer exist
    stale_ids = list(existing_ids - new_ids)

    if stale_ids:
        collection.delete(ids=stale_ids)

    return {
        "message": "Document indexed successfully",
        "document_id": document_id,
        "file_name": document_data.get("file_name"),
        "total_chunks_indexed": len(chunks),
        "collection_name": COLLECTION_NAME,
        "collection_total_chunks": collection.count()
    }





def search_similar_chunks(
    query: str,
    allowed_document_ids: list[int],
    allowed_departments: list[str],
    top_k: int = 5,
) -> list:
    """
    Search only documents and departments authorized
    for the authenticated user.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    # Fail closed.
    if not allowed_document_ids:
        return []

    

    collection = get_collection()

    if collection.count() == 0:
        return []

    model = get_embedding_model()

    query_embedding = model.encode(
        query,
        normalize_embeddings=True,
    ).tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={
            "document_id": {
                "$in": allowed_document_ids
            }
        },
        include=[
            "documents",
            "metadatas",
            "distances",
        ],
    )

    retrieved_chunks = []

    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for index in range(len(ids)):
        retrieved_chunks.append({
            "chunk_id": ids[index],
            "text": documents[index],
            "metadata": metadatas[index],
            "distance": distances[index],
        })

    return retrieved_chunks



def tokenize_text(text: str) -> list[str]:
    """
    Convert text into lowercase searchable terms.
    """

    if not text:
        return []

    return re.findall(
        r"[a-z0-9]+",
        text.casefold()
    )




def search_keyword_chunks(
    query: str,
    allowed_document_ids: list[int],
    top_k: int = 10,
) -> list:
    """
    Search document chunks using BM25 keyword ranking.

    IMPORTANT:
    Only chunks belonging to authorized document IDs
    are included in the keyword search.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    # Fail closed: no authorized documents means no results.
    if not allowed_document_ids:
        return []

    query_tokens = tokenize_text(query)

    if not query_tokens:
        return []

    collection = get_collection()

    if collection.count() == 0:
        return []

    # Retrieve only authorized documents from ChromaDB.
    records = collection.get(
        where={
            "document_id": {
                "$in": [int(doc_id) for doc_id in allowed_document_ids]
            }
        },
        include=[
            "documents",
            "metadatas"
        ]
    )

    ids = records.get("ids", [])
    documents = records.get("documents", [])
    metadatas = records.get("metadatas", [])

    if not ids or not documents:
        return []

    # Tokenize every authorized chunk.
    tokenized_documents = [
        tokenize_text(document or "")
        for document in documents
    ]

    # Remove completely empty documents while preserving alignment.
    valid_records = [
        (ids[index], documents[index], metadatas[index], tokens)
        for index, tokens in enumerate(tokenized_documents)
        if tokens
    ]

    if not valid_records:
        return []

    valid_ids = [record[0] for record in valid_records]
    valid_documents = [record[1] for record in valid_records]
    valid_metadatas = [record[2] for record in valid_records]
    valid_tokens = [record[3] for record in valid_records]

    # Build BM25 index.
    bm25 = BM25Okapi(valid_tokens)

    scores = bm25.get_scores(query_tokens)

    query_terms = set(query_tokens)

    ranked_indices = sorted(
        range(len(scores)),
        key=lambda index: scores[index],
        reverse=True
    )

    results = []

    for index in ranked_indices:

        document_terms = set(valid_tokens[index])

        # Do not return chunks with no matching query terms.
        if not query_terms.intersection(document_terms):
            continue

        results.append({
            "chunk_id": valid_ids[index],
            "text": valid_documents[index],
            "metadata": valid_metadatas[index],
            "keyword_score": float(scores[index]),
        })

        if len(results) >= top_k:
            break

    return results






def search_hybrid_chunks(
    query: str,
    allowed_document_ids: list[int],
    allowed_departments: list[str],
    top_k: int = 5,
) -> list:
    """
    Combine semantic search and BM25 keyword search
    using Reciprocal Rank Fusion.

    Both searches operate only on authorized documents.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    if not allowed_document_ids:
        return []

    candidate_k = max(top_k * 3, 10)

    # 1. Semantic retrieval.
    semantic_results = search_similar_chunks(
        query=query,
        allowed_document_ids=allowed_document_ids,
        allowed_departments=allowed_departments,
        top_k=candidate_k,
    )

    # 2. Keyword retrieval.
    keyword_results = search_keyword_chunks(
        query=query,
        allowed_document_ids=allowed_document_ids,
        top_k=candidate_k,
    )

    # 3. Combine results using Reciprocal Rank Fusion.
    combined = {}

    rrf_constant = 60

    def add_ranked_results(results: list, method: str):

        for rank, chunk in enumerate(results, start=1):

            chunk_id = chunk["chunk_id"]

            if chunk_id not in combined:
                combined[chunk_id] = {
                    **chunk,
                    "rrf_score": 0.0,
                    "retrieval_methods": [],
                }

            combined[chunk_id]["rrf_score"] += (
                1.0 / (rrf_constant + rank)
            )

            if method not in combined[chunk_id]["retrieval_methods"]:
                combined[chunk_id]["retrieval_methods"].append(method)

            # Preserve semantic distance if available.
            if "distance" in chunk:
                combined[chunk_id]["distance"] = chunk["distance"]

            # Preserve keyword score if available.
            if "keyword_score" in chunk:
                combined[chunk_id]["keyword_score"] = chunk["keyword_score"]

    add_ranked_results(
        semantic_results,
        "semantic"
    )

    add_ranked_results(
        keyword_results,
        "keyword"
    )

    # 4. Sort by combined RRF score.
    ranked_results = sorted(
        combined.values(),
        key=lambda item: item["rrf_score"],
        reverse=True
    )

    # 5. Return only the requested number of chunks.
    return ranked_results[:top_k]