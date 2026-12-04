
import sys

from app.database import SessionLocal
from app.models.user import User
from app.models.role import Role


def promote_to_admin(email: str):
    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.email == email
        ).first()

        if user is None:
            print("User not found. Register this account first.")
            return

        admin_role = db.query(Role).filter(
            Role.name == "Admin"
        ).first()

        if admin_role is None:
            print("Admin role not found. Run seed_roles.py first.")
            return

        user.role_id = admin_role.id
        db.commit()

        print(f"{email} is now an Admin.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python bootstrap_admin.py email@example.com")
        sys.exit(1)

    promote_to_admin(sys.argv[1])
