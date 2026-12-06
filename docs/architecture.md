
# SecureDocs AI — System Architecture

## 1. Overview

SecureDocs AI is a Retrieval-Augmented Generation (RAG) application that enables authenticated users to search private PDF and Excel documents using natural-language questions.

The system uses Role-Based Access Control (RBAC) to ensure users can retrieve only documents they are authorized to access.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, JavaScript, Tailwind CSS |
| Backend | Python, FastAPI |
| API Validation | Pydantic |
| ORM | SQLAlchemy |
| Relational Database | PostgreSQL |
| Vector Database | ChromaDB |
| Embedding Model | all-MiniLM-L6-v2 |
| PDF Processing | PyMuPDF |
| Excel Processing | Pandas, OpenPyXL |
| Authentication | JWT, Argon2 |
| Deployment | Docker, Docker Compose |

## 3. High-Level Architecture

```mermaid
flowchart TD
    U[User] --> FE[React Frontend]

    FE --> API[FastAPI Backend]

    API --> AUTH[Authentication and Authorization]
    AUTH --> DB[(PostgreSQL)]

    API --> UP[Document Upload]
    UP --> DP[Document Processing Pipeline]

    DP --> PDF[PDF and Excel Text Extraction]
    PDF --> CH[Text Chunking]
    CH --> EMB[Sentence Transformer Embeddings]

    EMB --> VS[(ChromaDB Vector Store)]
    DP --> DB

    FE --> Q[User Question]
    Q --> API

    API --> RBAC[RBAC Permission Check]
    RBAC --> DB
    RBAC --> RET[Secure Retrieval]

    RET --> VS
    RET --> RAG[RAG Service]
    RAG --> LLM[Language Model]
    LLM --> RAG

    RAG --> API
    API --> FE
    FE --> U
```

## 4. Document Processing Workflow

1. An authenticated user uploads a PDF or Excel file.
2. FastAPI validates the uploaded file.
3. The document is stored and its metadata is recorded in PostgreSQL.
4. PyMuPDF or Pandas extracts the document content.
5. Extracted text is divided into smaller chunks.
6. The embedding model converts chunks into numerical vectors.
7. ChromaDB stores the vectors and associated metadata.
8. Document processing status is updated in PostgreSQL.

## 5. Secure RAG Workflow

1. The user submits a natural-language question.
2. FastAPI identifies the authenticated user.
3. The RBAC layer checks the user's document permissions.
4. Secure retrieval searches only authorized document chunks.
5. Retrieved content is passed to the RAG service.
6. The language model generates a response using the retrieved context.
7. The response is returned to the frontend.

**Security principle:** Unauthorized document content must never be passed to the language model.

## 6. Data Storage

- PostgreSQL: User accounts, roles, document metadata, permissions, chat history and audit logs.
- ChromaDB: Document embeddings and retrieval metadata.
- File Storage: Uploaded and processed document files.

## 7. Deployment

Docker Compose manages the application services and their configuration. Persistent volumes are used for database and application data where configured.
