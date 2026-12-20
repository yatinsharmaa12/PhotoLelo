from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Credentials(BaseModel):
    email: str = ""
    password: str = Field("", max_length=256)
    name: str = ""
    mode: Literal["guest", "signup", "login"]


class Settings(BaseModel):
    name: str = Field(min_length=1, max_length=90)
    description: str = Field("", max_length=500)
    location: str = Field("", max_length=150)
    day: date
    retention: int = Field(30, ge=1, le=365)
    state: Literal["Live", "Upcoming", "Ended", "Archived"] = "Live"
    passcode: str = Field("", max_length=64)
    uploads: bool = True
    shared: bool = False
    review: bool = False


class Access(BaseModel):
    join: bool = False
    passcode: str = Field("", max_length=64)


class Upload(BaseModel):
    size: int = Field(gt=0, le=25 * 1024**2)
    checksum: str = Field(pattern="^[a-f0-9]{64}$")
