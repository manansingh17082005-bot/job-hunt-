from pydantic import BaseModel, Field
from typing import Optional

class ApplicationCreate(BaseModel):
    job_id: str = Field(min_length=1, max_length=300)
    title: str = Field(min_length=1, max_length=500)
    company: str = ""
    location: str = ""
    url: str = ""
    status: str = "Saved"
    notes: str = ""

class ApplicationUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
