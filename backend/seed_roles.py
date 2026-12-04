
from app.database import SessionLocal
from app.models.role import Role


DEFAULT_ROLES = [
    "Admin",
    "HR",
    "Finance",
    "Engineering"
]


def seed_roles():
    db = SessionLocal()

    try:
        for role_name in DEFAULT_ROLES:
            existing_role = db.query(Role).filter(
                Role.name == role_name
            ).first()

            if existing_role is None:
                db.add(Role(name=role_name))
                print(f"Created role: {role_name}")
            else:
                print(f"Already exists: {role_name}")

        db.commit()
        print("\nRole initialization completed.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_roles()
