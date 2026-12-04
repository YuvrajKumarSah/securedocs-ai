
from typing import Literal, Optional

from pydantic import BaseModel, model_validator


RoleName = Literal[
    "Admin",
    "HR",
    "Finance",
    "Engineering"
]

PermissionType = Literal[
    "read",
    "write",
    "delete"
]


class RoleAssignmentRequest(BaseModel):
    role_name: RoleName


class DocumentPermissionCreate(BaseModel):
    permission: PermissionType

    user_id: Optional[int] = None
    role_id: Optional[int] = None

    @model_validator(mode="after")
    def validate_target(self):
        if (self.user_id is None) == (self.role_id is None):
            raise ValueError(
                "Provide exactly one of user_id or role_id."
            )

        return self
