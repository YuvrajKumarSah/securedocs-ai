
from app.models.user import User


DEPARTMENT_ROLES = {
    "HR": ["HR"],
    "Finance": ["Finance"],
    "Engineering": ["Engineering"],
}


def get_allowed_departments(user: User) -> list[str]:
    """
    Determine departments from the authenticated user's role.

    Admin is unrestricted at the department level.
    Non-Admin users fail closed if their role is not mapped.
    """

    if user.role is None:
        return []

    role_name = user.role.name

    if role_name == "Admin":
        return ["HR", "Finance", "Engineering"]

    return DEPARTMENT_ROLES.get(role_name, [])
