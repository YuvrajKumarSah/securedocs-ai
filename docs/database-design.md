
# SecureDocs AI — Database Design

## 1. Overview

SecureDocs AI uses PostgreSQL as its relational database.

The database manages user authentication, role-based access control (RBAC), document metadata, document permissions, chat history, and audit records.

SQLAlchemy is used as the Object Relational Mapper (ORM).

## 2. Entity Relationship Diagram

The following ER diagram represents the seven SQLAlchemy models implemented in the project.

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o{ DOCUMENTS : uploads
    USERS ||--o{ CHAT_SESSIONS : owns
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains
    USERS ||--o{ AUDIT_LOGS : generates
    DOCUMENTS ||--o{ DOCUMENT_PERMISSIONS : has
    USERS o|--o{ DOCUMENT_PERMISSIONS : receives
    ROLES o|--o{ DOCUMENT_PERMISSIONS : receives

    ROLES {
        int id PK
        string name UK
    }

    USERS {
        int id PK
        string full_name
        string email UK
        string hashed_password
        int role_id FK
        int is_active
        datetime created_at
    }

    DOCUMENTS {
        int id PK
        string title
        string file_name
        string file_path
        string file_type
        int file_size
        string processing_status
        int uploaded_by FK
        datetime created_at
    }

    DOCUMENT_PERMISSIONS {
        int id PK
        int document_id FK
        int user_id FK
        int role_id FK
        string permission
    }

    CHAT_SESSIONS {
        int id PK
        string title
        int user_id FK
        datetime created_at
    }

    CHAT_MESSAGES {
        int id PK
        int session_id FK
        string role
        text content
        json sources
        datetime created_at
    }

    AUDIT_LOGS {
        int id PK
        int user_id FK
        string action
        string resource
        text details
        datetime created_at
    }
```

## 3. Database Tables

### 3.1 Roles

Table name: `roles`

Stores application roles used for role-based access control.

| Column | Data Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| name | String(50) | Unique, Not Null |

**Relationship:**
- One role can be assigned to multiple users.
- One role can have multiple document permission records.

### 3.2 Users

Table name: `users`

Stores registered user information and authentication details.

| Column | Data Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| full_name | String(100) | Not Null |
| email | String(255) | Unique, Not Null, Indexed |
| hashed_password | String(255) | Not Null |
| role_id | Integer | Foreign Key → roles.id |
| is_active | Integer | Not Null, Default 1 |
| created_at | DateTime | Server Default: Current Timestamp |

**Relationships:**
- Each user belongs to one role.
- One user can upload multiple documents.
- One user can receive multiple document permissions.
- One user can own multiple chat sessions.
- One user can generate multiple audit log records.

### 3.3 Documents

Table name: `documents`

Stores document metadata and file storage information.

| Column | Data Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| title | String(255) | Not Null |
| file_name | String(255) | Not Null |
| file_path | String(500) | Not Null |
| file_type | String(100) | Nullable |
| file_size | Integer | Nullable |
| processing_status | String(30) | Not Null, Default uploaded |
| uploaded_by | Integer | Foreign Key → users.id |
| created_at | DateTime | Server Default: Current Timestamp |

**Relationships:**
- Each document belongs to one uploading user.
- One document can have multiple permission records.

### 3.4 Document Permissions

Table name: `document_permissions`

Controls access to documents through user-based or role-based permissions.

| Column | Data Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| document_id | Integer | Foreign Key → documents.id |
| user_id | Integer | Nullable, Foreign Key → users.id |
| role_id | Integer | Nullable, Foreign Key → roles.id |
| permission | String(20) | Not Null |

**Supported permissions:**
- `read`
- `write`
- `delete`

**Important database constraints:**

1. A permission must target either a user or a role.
2. Both user_id and role_id cannot be populated simultaneously.
3. Both user_id and role_id cannot be NULL simultaneously.
4. A document cannot have duplicate permission records for the same user.
5. A document cannot have duplicate permission records for the same role.

The model implements these rules using CheckConstraint and UniqueConstraint.

### 3.5 Chat Sessions

Table name: `chat_sessions`

Stores individual conversations belonging to authenticated users.

| Column | Data Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| title | String(255) | Nullable |
| user_id | Integer | Foreign Key → users.id |
| created_at | DateTime | Server Default: Current Timestamp |

**Relationships:**
- Each chat session belongs to one user.
- One chat session can contain multiple messages.
- Deleting a chat session also deletes its associated messages through the configured ORM cascade.

### 3.6 Chat Messages

Table name: `chat_messages`

Stores user questions and AI-generated responses.

| Column | Data Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| session_id | Integer | Foreign Key → chat_sessions.id |
| role | String(20) | Not Null |
| content | Text | Not Null |
| sources | JSON | Nullable, Default Empty List |
| created_at | DateTime | Server Default: Current Timestamp |

**Relationships:**
- Each message belongs to one chat session.
- One chat session can contain multiple messages.

The sources column stores citation/source information associated with chat responses.

### 3.7 Audit Logs

Table name: `audit_logs`

Stores application activity and security-related records.

| Column | Data Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| user_id | Integer | Nullable, Foreign Key → users.id |
| action | String(100) | Not Null |
| resource | String(255) | Nullable |
| details | Text | Nullable |
| created_at | DateTime | Server Default: Current Timestamp |

**Relationships:**
- Each audit log can be associated with one user.
- A user can generate multiple audit log records.
- The user_id field is nullable, allowing records without an associated user.

## 4. Database Relationships Summary

| Relationship | Type |
|---|---|
| Roles → Users | One-to-Many |
| Roles → Document Permissions | One-to-Many |
| Users → Documents | One-to-Many |
| Users → Document Permissions | One-to-Many |
| Documents → Document Permissions | One-to-Many |
| Users → Chat Sessions | One-to-Many |
| Chat Sessions → Chat Messages | One-to-Many |
| Users → Audit Logs | One-to-Many |

## 5. Primary Keys and Foreign Keys

Primary keys uniquely identify records in each table.

Foreign keys maintain relationships between related database tables.

| Table | Primary Key | Foreign Keys |
|---|---|---|
| roles | id | None |
| users | id | role_id |
| documents | id | uploaded_by |
| document_permissions | id | document_id, user_id, role_id |
| chat_sessions | id | user_id |
| chat_messages | id | session_id |
| audit_logs | id | user_id |

## 6. Role-Based Access Control (RBAC)

SecureDocs AI implements document-level access control through the document_permissions table.

The permission system supports two types of assignments:

**User-based permissions:**
A document can be assigned directly to an individual user.

**Role-based permissions:**
A document can be assigned to a role, allowing users with that role to receive the corresponding permission.

The database constraints ensure that each permission record targets exactly one user or one role.

## 7. Database Design Considerations

- Passwords are stored as hashes rather than plain text.
- Email addresses are unique.
- Foreign keys maintain referential relationships.
- Document permissions use database constraints to prevent invalid assignments.
- Chat history is associated with individual users.
- Audit records can be retained without an associated user.
- Document metadata is stored separately from document contents and vector embeddings.

## 8. Technology Used

- Database: PostgreSQL
- ORM: SQLAlchemy
- Backend: Python and FastAPI
- Vector Database: ChromaDB

---

**Note:** This documentation describes the SQLAlchemy model definitions. Database migrations and the deployed PostgreSQL schema should also be checked when verifying the actual production database.
