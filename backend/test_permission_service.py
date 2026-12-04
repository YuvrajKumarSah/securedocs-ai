
import sys

from app.database import SessionLocal
from app.models.user import User
from app.models.document import Document

from app.services.permission_service import (
    has_document_permission
)


def main():
    if len(sys.argv) != 3:
        print(
            "Usage: python test_permission_service.py "
            "user@example.com document_id"
        )
        return

    email = sys.argv[1]
    document_id = int(sys.argv[2])

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.email == email
        ).first()

        document = db.query(Document).filter(
            Document.id == document_id
        ).first()

        if user is None or document is None:
            print("User or document not found.")
            return

        for action in ["read", "write", "delete"]:
            allowed = has_document_permission(
                db=db,
                user=user,
                document=document,
                required_permission=action
            )

            print(f"{action.upper()}: {allowed}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
