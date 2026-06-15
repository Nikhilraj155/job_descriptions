from pydantic import BaseModel, Field
from typing import List, Optional
from uuid import UUID


class MatchRequest(BaseModel):
    job_id: UUID = Field(..., description="UUID of the job description to match against")
    top_k: int = Field(default=10, ge=1, le=50, description="Number of top candidates to return")


class ScoreBreakdown(BaseModel):
    semantic_similarity: float = 0.0
    skill_overlap: float = 0.0
    experience_fit: float = 0.0
    specialization_match: float = 0.0
    location_match: float = 0.0


class CandidatePersonalInfo(BaseModel):
    prefix: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None


class CandidateDetails(BaseModel):
    personal_info: Optional[CandidatePersonalInfo] = None
    specialization: Optional[str] = None
    current_designation: Optional[str] = None
    current_hospital: Optional[str] = None
    experience_years: Optional[float] = None
    skills: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    education: List[str] = Field(default_factory=list)
    location: Optional[str] = None


class MatchResult(BaseModel):
    resume_id: UUID
    candidate_name: Optional[str] = None
    overall_score: float
    breakdown: ScoreBreakdown
    candidate_details: CandidateDetails


class JobSummary(BaseModel):
    job_id: UUID
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    location: Optional[str] = None
    industry: Optional[str] = None
    employment_type: Optional[str] = None


class MatchResponse(BaseModel):
    job: JobSummary
    matches: List[MatchResult] = Field(default_factory=list)
    total_candidates: int = 0
