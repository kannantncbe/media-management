
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, ConfigDict, Field, model_validator

UserRole = Literal["user", "admin"]


class UserCreate(BaseModel):

    email: EmailStr

    full_name: str = Field(
        min_length=3,
        max_length=150
    )

    password: str = Field(
        min_length=8,
        max_length=128
    )

    role: UserRole = "user"

class UserUpdate(BaseModel):

    email: EmailStr | None = None

    full_name: str | None = Field(
        default=None,
        min_length=3,
        max_length=150
    )

    is_active: bool | None = None

    role: UserRole | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_update_data(cls, values):

        if not isinstance(values, dict):
            return values

        # Reject empty request body
        if not values:
            raise ValueError(
                "At least one field is required for update"
            )

        # Reject explicit null values
        for field, value in values.items():

            if value is None:
                raise ValueError(
                    f"{field} cannot be null"
                )

        return values

class UserResponse(BaseModel):

    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )
