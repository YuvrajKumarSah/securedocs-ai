from pydantic import BaseModel, ConfigDict, model_validator


class DocumentPermissionCreate(BaseModel):
    user_id: int | None = None
    role_id: int | None = None
    permission: str = "read"

    @model_validator(mode="after")
    def validate_target_and_permission(self):
        # Exactly one target must be provided.
        if (self.user_id is None) == (self.role_id is None):
            raise ValueError(
                "Provide either user_id or role_id, not both."
            )

        if self.permission not in {"read", "write", "delete"}:
            raise ValueError(
                "Permission must be read, write, or delete."
            )

        return self


class DocumentPermissionResponse(BaseModel):
    id: int
    document_id: int
    user_id: int | None
    role_id: int | None
    permission: str

    model_config = ConfigDict(from_attributes=True)