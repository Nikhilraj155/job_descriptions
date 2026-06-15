import json
from datetime import datetime
from app.database import SessionLocal
from app.models import (
    JobDescription, JobSkill, JobEducationRequirement,
    JobCertification, JobResponsibility,
)
from app.services.jd_parser import JobDescriptionParseResult
from app.utils.logger import get_logger

logger = get_logger(__name__)


def save_job_description(
    original_text: str,
    result: JobDescriptionParseResult,
) -> None:
    try:
        db = SessionLocal()
        try:
            data = result.response
            job = JobDescription(
                original_text=original_text,
                job_title=data.job_title,
                company_name=result.company_name,
                location=result.location,
                employment_type=data.employment_type,
                salary_min=result.salary_min,
                salary_max=result.salary_max,
                salary_currency=result.salary_currency,
                experience_min=None,
                experience_max=None,
                summary=result.summary,
                industry=data.industry,
                requirements=json.dumps(data.experience_required, ensure_ascii=False) if data.experience_required else None,
                keywords=json.dumps(data.keywords, ensure_ascii=False) if data.keywords else None,
                created_at=datetime.utcnow().isoformat(),
            )
            db.add(job)
            db.flush()

            for skill in result.required_skills:
                db.add(JobSkill(job_id=job.id, skill=skill, is_required=True, category="technical"))

            for skill in result.preferred_skills:
                db.add(JobSkill(job_id=job.id, skill=skill, is_required=False, category="technical"))

            for s in data.soft_skills:
                db.add(JobSkill(job_id=job.id, skill=s, is_required=True, category="soft"))

            for degree in data.education:
                db.add(JobEducationRequirement(
                    job_id=job.id,
                    degree=degree,
                    required=True,
                ))

            all_certs = data.certifications_required + data.certifications_preferred
            for cert in all_certs:
                db.add(JobCertification(job_id=job.id, name=cert, required=cert in data.certifications_required))

            for resp in data.responsibilities:
                db.add(JobResponsibility(job_id=job.id, responsibility=resp))

            db.commit()
            logger.info(f"Saved parsed job description {job.id}: {data.job_title}")
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to save job description to database: {e}", exc_info=True)
