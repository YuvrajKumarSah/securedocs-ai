# SecureDocs AI

**A RAG-Based Enterprise Document Search System with Role-Based Access Control (RBAC)**

SecureDocs AI is an AI-powered enterprise document assistant that allows users to upload, process, search and ask questions about private PDF and Excel documents. It uses Retrieval-Augmented Generation (RAG) to generate context-aware answers while enforcing role-based and document-level access permissions.

## Project Overview

Organizations store important information across PDFs, spreadsheets and other documents. Finding relevant information manually can be time-consuming. However, allowing every employee to search every document creates serious data confidentiality risks.

SecureDocs AI addresses these problems by combining semantic document retrieval, AI-generated answers and permission-aware access control.

## Problem Statement

Traditional document search systems often rely on filenames or basic keyword matching. They may not understand the meaning of a user's question, and they can expose sensitive information if document permissions are not enforced during retrieval.

SecureDocs AI aims to provide:
- Natural-language search over enterprise documents.
- Context-aware answers using retrieved document content.
- Role-based and document-level access restrictions.
- Source references for retrieved information.
- Secure document management and auditability.

## Key Features

- User registration and JWT-based authentication.
- Role-based access control.
- PDF and Excel document upload and processing.
- Text extraction, chunking and embedding generation.
- Semantic search using ChromaDB.
- Retrieval-Augmented Generation (RAG).
- Permission-aware document retrieval.
- AI answers with source references.
- Chat sessions and conversation history.
- Admin document and user management.
- Document permission management.
- Document deletion and associated vector cleanup.
- Audit logging for important security events.
- Docker-based local deployment.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Vector database | ChromaDB |
| Embedding model | sentence-transformers/all-MiniLM-L6-v2 |
| LLM | OpenAI API (configured model: gpt-4o-mini) |
| Authentication | JWT |
| Password hashing | Argon2 |
| Document processing | PyMuPDF, Pandas, OpenPyXL |
| Deployment | Docker, Docker Compose, Nginx |

*Confirm the listed model names and libraries against the final configuration before publishing.*

## System Architecture

```mermaid
flowchart TD
    U[User / Admin] --> F[React Frontend]
    F --> API[FastAPI Backend]
    API --> AUTH[JWT Authentication]
    AUTH --> RBAC[Role and Permission Checks]
    RBAC --> PG[(PostgreSQL)]
    RBAC --> RET[Secure Retrieval Service]
    RET --> CH[(ChromaDB)]
    CH --> RAG[RAG Service]
    RAG --> LLM[OpenAI API]
    LLM --> API
    API --> F
    DOC[PDF / Excel Upload] --> API
    API --> PROC[Extraction and Chunking]
    PROC --> CH
    API --> AUD[Audit Logs]
    AUD --> PG
```

## Document Processing Workflow

1. An authorized user uploads a PDF or Excel document.
2. The backend extracts the document's text.
3. Extracted content is divided into chunks.
4. The embedding model converts chunks into vector representations.
5. ChromaDB stores the vectors and associated metadata.
6. PostgreSQL stores application records and permission information.
7. When a user asks a question, the backend checks their access permissions.
8. Only authorized document chunks are passed to the RAG pipeline.
9. The LLM generates an answer using the retrieved context.
10. The frontend displays the answer and available source references.

## Database Design

The PostgreSQL database contains application entities including:

- **Users:** Account information and role assignments.
- **Roles:** Role definitions.
- **Documents:** Document metadata and processing status.
- **Document Permissions:** Document-level access permissions.
- **Chat Sessions:** User conversation sessions.
- **Chat Messages:** Messages associated with chat sessions.
- **Audit Logs:** Recorded security and administrative events.

ChromaDB stores document embeddings and retrieval metadata separately from PostgreSQL.

## Installation and Local Setup

### Prerequisites

- Git
- Python 3.12 or another version supported by the project dependencies
- Node.js and npm
- Docker Desktop with Docker Compose
- PostgreSQL, if using a locally managed PostgreSQL instance

### Clone the repository

```bash
git clone https://github.com/YuvrajKumarSah/securedocs-ai.git
cd securedocs-ai
```

### Configure environment variables

Before starting Docker Compose, create the following environment files in the project root:

- `.env.db` — PostgreSQL database configuration.
- `.env.docker` — Backend application configuration.

Use the required variables from your application configuration.

Required backend settings may include:

- DATABASE_URL
- SECRET_KEY
- ACCESS_TOKEN_EXPIRE_MINUTES
- OPENAI_API_KEY

Never commit actual passwords, API keys or secret values. Keep local environment files excluded through `.gitignore`.

### Run using Docker Compose

```bash
docker compose up --build
```

To stop the containers:

```bash
docker compose down
```

Consult the Docker configuration and environment example files for the exact service configuration.

### Access the application

- Frontend: `http://localhost:3000` or the port configured in Docker Compose.
- Backend API: `http://localhost:8000`
- API documentation: `http://localhost:8000/docs`

*Update these URLs if your Compose configuration exposes different ports.*

## API Documentation

FastAPI provides interactive API documentation through Swagger UI.

Local API documentation:

`http://localhost:8000/docs`

The API includes authentication, document management, chat, administration and audit-related functionality.

| Area | Purpose |
|---|---|
| Authentication | Registration, login and current-user information |
| Documents | Upload, process, index and delete documents |
| Chat | Ask questions and manage conversations |
| Administration | Manage users and document permissions |
| Audit Logs | Review recorded security events |

Refer to Swagger UI for the exact available routes, request schemas and authentication requirements.

## Security Implementation

SecureDocs AI incorporates several security controls:

- JWT-based authentication.
- Argon2 password hashing.
- Role-based access control.
- Document-level permission checks.
- Authorization before document chunks enter the LLM context.
- Protected administrative operations.
- Ownership checks for chat sessions.
- Audit logging for important events.
- Environment-based secret configuration.

## Screenshots

Add application screenshots to the `docs/screenshots/` directory.

Suggested screenshots:
1. Login page.
2. User dashboard.
3. Admin dashboard.
4. Document upload and processing.
5. Document permission management.
6. AI chat response with source references.
7. Audit log page.

## Deployment

The application supports Docker-based local deployment through Docker Compose.

**Live application:** [Add deployed frontend URL when available]

**Backend API:** [Add deployed API URL when available]

**API documentation:** [Add deployed API documentation URL when available]

## Future Improvements

- Hybrid semantic and keyword retrieval improvements.
- More advanced retrieval ranking.
- Improved document format support.
- Document version management.
- Background document processing.
- More detailed security monitoring.
- Automated integration and end-to-end testing.
- Production deployment improvements.

## Author

Developed as an enterprise document search and security project using FastAPI, React, PostgreSQL, ChromaDB and Retrieval-Augmented Generation.

## Screenshots

### Login
![Login](docs/screenshots/login.png)

### User Dashboard
![User Dashboard](docs/screenshots/user-dashboard.png)

### Admin Dashboard
![Admin Dashboard](docs/screenshots/admin-dashboard.png)

### AI Chat
![AI Chat](docs/screenshots/ai-chat.png)

### Document Permissions
![Permissions](docs/screenshots/permissions.png)

### Audit Logs
![Audit Logs](docs/screenshots/audit-logs.png)