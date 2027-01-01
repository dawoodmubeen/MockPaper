from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Profile(Input):
    display_name: Name
    institution: str = Field(max_length=160)
    study_level: str = Field(max_length=80)
    bio: str = Field(max_length=500)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Identity(BaseModel):
    id: str
    email: str
    role: str
    profile: Profile


class Member(BaseModel):
    id: str
    email: str
    role: str


class Page(BaseModel):
    users: list[Member]
    next_cursor: str | None
