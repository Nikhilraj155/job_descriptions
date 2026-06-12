from pydantic import BaseModel, Field
from typing import List, Optional


class EducationRequirementSchema(BaseModel):
    degree: Optional[str] = None
    required: bool = True


class LicenseCertificationSchema(BaseModel):
    name: str
    required: bool = True


class SkillCategorySchema(BaseModel):
    technical: List[str] = Field(default_factory=list)
    soft: List[str] = Field(default_factory=list)


class ExperienceRequirementSchema(BaseModel):
    min_years: Optional[float] = None
    max_years: Optional[float] = None


class JobDescriptionParseRequest(BaseModel):
    job_description_text: str = Field(
        ...,
        min_length=10,
        max_length=50000,
        description="Raw job description text to parse"
    )


class JobDescriptionParseResponse(BaseModel):
    job_title: Optional[str] = None
    industry: Optional[str] = None
    employment_type: Optional[str] = None
    experience_required: ExperienceRequirementSchema = Field(default_factory=ExperienceRequirementSchema)
    education: List[EducationRequirementSchema] = Field(default_factory=list)
    licenses_certifications: List[LicenseCertificationSchema] = Field(default_factory=list)
    skills: SkillCategorySchema = Field(default_factory=SkillCategorySchema)
    responsibilities: List[str] = Field(default_factory=list)
    requirements: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
