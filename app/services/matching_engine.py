import math
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import joinedload
from pgvector.sqlalchemy import Vector

from app.database import SessionLocal
from app.models import (
    JobDescription,
    ParsedResumeRef, PersonalInfoRef, EducationRef,
    ExperienceRef, WorkHistoryRef,
    ResumeSkillRef, ResumeCertificationRef, ResumeLanguageRef,
)
from app.services.embedding_service import embedding_service
from app.schemas.matching import (
    MatchResult, ScoreBreakdown, CandidateDetails,
    CandidatePersonalInfo, JobSummary,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)

_SEMANTIC_WEIGHT = 0.40
_SKILL_WEIGHT = 0.30
_EXPERIENCE_WEIGHT = 0.15
_SPECIALIZATION_WEIGHT = 0.10
_LOCATION_WEIGHT = 0.05


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return max(0.0, min(1.0, dot))


def _jaccard_similarity(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    intersection = a & b
    union = a | b
    return len(intersection) / len(union)


def _experience_fit(resume_years: Optional[float], jd_min: Optional[float], jd_max: Optional[float]) -> float:
    if resume_years is None:
        return 0.0
    if jd_min is None and jd_max is None:
        return 0.5
    jd_min = jd_min or 0
    jd_max = jd_max or 30
    if jd_min <= resume_years <= jd_max:
        return 1.0
    midpoint = (jd_min + jd_max) / 2
    distance = abs(resume_years - midpoint)
    half_range = max((jd_max - jd_min) / 2, 1)
    return max(0.0, 1.0 - distance / half_range)


def _location_match(resume_city: Optional[str], resume_state: Optional[str], jd_location: Optional[str]) -> float:
    if not jd_location:
        return 0.5
    if not resume_city and not resume_state:
        return 0.0
    jd_lower = jd_location.lower()
    if resume_city and resume_city.lower() in jd_lower:
        return 1.0
    if resume_state and resume_state.lower() in jd_lower:
        return 0.75
    return 0.0


def _build_candidate_name(pi: Optional[PersonalInfoRef]) -> Optional[str]:
    if not pi:
        return None
    parts = []
    if pi.prefix:
        parts.append(pi.prefix)
    if pi.first_name:
        parts.append(pi.first_name)
    if pi.last_name:
        parts.append(pi.last_name)
    return " ".join(parts) if parts else None


def _get_jd_skills_certs(job_id: UUID) -> Tuple[set, set, Optional[float], Optional[float]]:
    db = SessionLocal()
    try:
        job = db.query(JobDescription).options(
            joinedload(JobDescription.skills),
            joinedload(JobDescription.certifications),
        ).filter(JobDescription.id == job_id).first()

        if not job:
            return set(), set(), None, None

        skills = set()
        for s in job.skills:
            if s.skill:
                skills.add(s.skill.lower())

        certs = set()
        for c in job.certifications:
            if c.name:
                certs.add(c.name.lower())

        return skills, certs, job.experience_min, job.experience_max
    finally:
        db.close()


def match_resumes(job_id: UUID, top_k: int = 10) -> Tuple[List[MatchResult], Optional[JobSummary], int]:
    db = SessionLocal()
    try:
        job = db.query(JobDescription).filter(JobDescription.id == job_id).first()
        if not job:
            logger.warning(f"Job {job_id} not found")
            return [], None, 0

        job_summary = JobSummary(
            job_id=job.id,
            job_title=job.job_title,
            company_name=job.company_name,
            location=job.location,
            industry=job.industry,
            employment_type=job.employment_type,
        )

        jd_skills, jd_certs, jd_exp_min, jd_exp_max = _get_jd_skills_certs(job_id)
        jd_all_skills = jd_skills | jd_certs

        candidate_ids_with_sim = []
        if job.embedding is not None and embedding_service.is_available():
            try:
                vector = job.embedding
                if hasattr(vector, 'tolist'):
                    vector = vector.tolist()
                cosine_distance = ParsedResumeRef.embedding.cosine_distance(vector)
                stmt = (
                    select(ParsedResumeRef.id, cosine_distance.label("distance"))
                    .where(ParsedResumeRef.embedding.isnot(None))
                    .order_by(cosine_distance)
                    .limit(top_k * 5)
                )
                rows = db.execute(stmt).all()
                for row in rows:
                    resume_id, dist = row
                    sim = 1.0 - float(dist)
                    candidate_ids_with_sim.append((resume_id, max(0.0, sim)))
                logger.info(f"pgvector found {len(candidate_ids_with_sim)} candidates for job {job_id}")
            except Exception as e:
                logger.warning(f"pgvector search failed, falling back: {e}")

        if not candidate_ids_with_sim:
            all_ids = db.query(ParsedResumeRef.id).all()
            candidate_ids_with_sim = [(r.id, 0.0) for r in all_ids]

        resume_ids = [r_id for r_id, _ in candidate_ids_with_sim]
        sim_map = dict(candidate_ids_with_sim)

        resumes = db.query(ParsedResumeRef).options(
            joinedload(ParsedResumeRef.personal_info),
            joinedload(ParsedResumeRef.experience).joinedload(ExperienceRef.work_history),
            joinedload(ParsedResumeRef.education),
            joinedload(ParsedResumeRef.skills),
            joinedload(ParsedResumeRef.certifications),
            joinedload(ParsedResumeRef.languages),
        ).filter(ParsedResumeRef.id.in_(resume_ids)).all()

        resume_map = {r.id: r for r in resumes}

        results = []
        for resume_id in resume_ids:
            full_resume = resume_map.get(resume_id)
            if not full_resume:
                continue

            semantic_sim = sim_map.get(resume_id, 0.0)
            pi = full_resume.personal_info
            exp = full_resume.experience

            resume_skills_set = set(s.skill.lower() for s in full_resume.skills if s.skill)
            resume_certs_set = set(c.certification.lower() for c in full_resume.certifications if c.certification)
            resume_all_skills = resume_skills_set | resume_certs_set
            skill_score = _jaccard_similarity(jd_all_skills, resume_all_skills)

            exp_years = exp.experience_years if exp else None
            exp_score = _experience_fit(exp_years, jd_exp_min, jd_exp_max)

            spec_score = 0.0
            if exp and exp.specialization and job.industry:
                spec_lower = exp.specialization.lower()
                ind_lower = job.industry.lower()
                if spec_lower in ind_lower or ind_lower in spec_lower:
                    spec_score = 1.0
                elif jd_skills:
                    if any(s in spec_lower for s in jd_skills) or any(spec_lower in s for s in jd_skills):
                        spec_score = 0.75

            loc_score = _location_match(
                pi.city if pi else None,
                pi.state if pi else None,
                job.location
            )

            overall = (
                _SEMANTIC_WEIGHT * semantic_sim
                + _SKILL_WEIGHT * skill_score
                + _EXPERIENCE_WEIGHT * exp_score
                + _SPECIALIZATION_WEIGHT * spec_score
                + _LOCATION_WEIGHT * loc_score
            )

            candidate_name = _build_candidate_name(pi)
            loc_str = None
            if pi and (pi.city or pi.state):
                loc_str = ", ".join(filter(None, [pi.city, pi.state]))

            education_strs = [e.degree for e in full_resume.education if e.degree]

            results.append(MatchResult(
                resume_id=full_resume.id,
                candidate_name=candidate_name,
                overall_score=round(overall, 4),
                breakdown=ScoreBreakdown(
                    semantic_similarity=round(semantic_sim, 4),
                    skill_overlap=round(skill_score, 4),
                    experience_fit=round(exp_score, 4),
                    specialization_match=round(spec_score, 4),
                    location_match=round(loc_score, 4),
                ),
                candidate_details=CandidateDetails(
                    personal_info=CandidatePersonalInfo(
                        prefix=pi.prefix if pi else None,
                        first_name=pi.first_name if pi else None,
                        last_name=pi.last_name if pi else None,
                        email=pi.email if pi else None,
                        phone=pi.phone if pi else None,
                        city=pi.city if pi else None,
                        state=pi.state if pi else None,
                        country=pi.country if pi else None,
                    ) if pi else None,
                    specialization=exp.specialization if exp else None,
                    current_designation=exp.current_designation if exp else None,
                    current_hospital=exp.current_hospital if exp else None,
                    experience_years=exp.experience_years if exp else None,
                    skills=[s.skill for s in full_resume.skills if s.skill],
                    certifications=[c.certification for c in full_resume.certifications if c.certification],
                    education=education_strs,
                    location=loc_str,
                ),
            ))

        results.sort(key=lambda r: r.overall_score, reverse=True)
        top_results = results[:top_k]

        return top_results, job_summary, len(results)
    finally:
        db.close()
