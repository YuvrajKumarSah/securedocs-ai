from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models.user import User
from app.models.document import Document
from app.models.chat_session import ChatSession
from app.models.chat_message import ChatMessage
from app.routes.auth import get_current_user
from app.services.secure_retrieval_service import get_allowed_document_ids
from app.services.department_access_service import get_allowed_departments
from app.services.vector_store_service import search_hybrid_chunks
from app.services.rag_service import generate_rag_answer

router = APIRouter(prefix="/chat", tags=["Chat"])


class ChatQuery(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: int | None = Field(default=None, ge=1)


class CreateChatSession(BaseModel):
    title: str | None = Field(default="New chat", max_length=255)


def _session_payload(session: ChatSession, db: Session) -> dict:
    message_count = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .count()
    )
    return {
        "id": session.id,
        "title": session.title or "New chat",
        "created_at": session.created_at,
        "message_count": message_count,
    }


def _get_owned_session(
    session_id: int,
    current_user: User,
    db: Session,
) -> ChatSession:
    session = (
        db.query(ChatSession)
        .filter(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
        .first()
    )
    if session is None:
        # Do not reveal whether another user's session exists.
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return session


@router.post("/sessions")
def create_chat_session(
    request: CreateChatSession,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title = (request.title or "New chat").strip()[:255] or "New chat"
    session = ChatSession(user_id=current_user.id, title=title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"session": _session_payload(session, db)}


@router.get("/sessions")
def list_chat_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(desc(ChatSession.created_at), desc(ChatSession.id))
        .all()
    )
    return {"sessions": [_session_payload(session, db) for session in sessions]}


@router.get("/sessions/{session_id}")
def get_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(session_id, current_user, db)
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )
    return {
        "session": _session_payload(session, db),
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "sources": message.sources or [],
                "created_at": message.created_at,
            }
            for message in messages
        ],
    }


@router.delete("/sessions/{session_id}")
def delete_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _get_owned_session(session_id, current_user, db)
    db.delete(session)
    db.commit()
    return {"message": "Chat session deleted."}


@router.post("/query")
def secure_document_query(
    request: ChatQuery,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Create a session when the frontend sends its first question without one.
    if request.session_id is None:
        session = ChatSession(
            user_id=current_user.id,
            title=request.question.strip()[:80] or "New chat",
        )
        db.add(session)
        db.flush()
    else:
        session = _get_owned_session(
            request.session_id,
            current_user,
            db,
        )
        if not session.title or session.title == "New chat":
            session.title = request.question.strip()[:80] or "New chat"

    # Save user question in the same transaction as the answer.
    user_message = ChatMessage(
        session_id=session.id,
        role="user",
        content=request.question.strip(),
        sources=[],
    )
    db.add(user_message)

    try:
        role_name = current_user.role.name if current_user.role else None

        if role_name == "Admin":
            allowed_departments = ["HR", "Finance", "Engineering"]
        else:
            allowed_departments = get_allowed_departments(current_user)

        allowed_document_ids = get_allowed_document_ids(
            db=db,
            user=current_user,
        )

        chunks = search_hybrid_chunks(
            query=request.question,
            allowed_document_ids=allowed_document_ids,
            allowed_departments=allowed_departments,
            top_k=5,
        )

        # Defense in depth: only authorized document chunks may reach the LLM.
        authorized_ids = set(allowed_document_ids)

        documents_by_id = {
            document.id: document
            for document in (
                db.query(Document)
                .filter(Document.id.in_(allowed_document_ids))
                .all()
            )
        } if allowed_document_ids else {}

        safe_chunks = []
        for chunk in chunks:
            metadata = chunk.get("metadata", {})
            document_id = metadata.get("document_id")

            if document_id not in authorized_ids:
                continue

            enriched_chunk = {
                **chunk,
                "metadata": dict(metadata),
            }

            document = documents_by_id.get(document_id)
            if document:
                enriched_chunk["metadata"]["file_name"] = (
                    document.title or document.file_name
                )

            safe_chunks.append(enriched_chunk)

        result = generate_rag_answer(
            user_question=request.question,
            retrieved_chunks=safe_chunks,
        )

        answer = result.get("answer") or "The assistant returned an empty response."
        sources = result.get("sources") or []
        if not isinstance(sources, list):
            sources = []

        assistant_message = ChatMessage(
            session_id=session.id,
            role="assistant",
            content=answer,
            sources=sources,
        )
        db.add(assistant_message)
        db.commit()
        db.refresh(session)

        return {
            "answer": answer,
            "sources": sources,
            "session_id": session.id,
            "session_title": session.title or "New chat",
        }

    except Exception:
        db.rollback()
        raise
