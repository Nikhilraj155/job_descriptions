from pydantic import BaseModel, Field
from typing import List, Optional


class JobDescriptionParseRequest(BaseModel):
    job_description_text: str = Field(
        ...,
        min_length=10,
        max_length=50000,
        description="Raw job description text to parse"
    )


class MedicalJobDescriptionResponse(BaseModel):
    job_id: Optional[str] = Field(None, description="Unique identifier for the stored job description")
    job_title: Optional[str] = None
    department: Optional[str] = None
    industry: Optional[str] = None
    employment_type: Optional[str] = None
    work_mode: Optional[str] = None
    location: Optional[str] = None
    education: List[str] = Field(default_factory=list)
    certifications_required: List[str] = Field(default_factory=list)
    certifications_preferred: List[str] = Field(default_factory=list)
    experience_required: List[str] = Field(default_factory=list)
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    benefits: List[str] = Field(default_factory=list)
    salary: Optional[dict] = None
    keywords: List[str] = Field(default_factory=list)
