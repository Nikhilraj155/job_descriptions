import json
from datetime import datetime
from sqlalchemy import update
from app.database import SessionLocal
from app.models import (
    JobDescription, JobSkill, JobEducationRequirement,
    JobCertification, JobResponsibility,
)
from app.services.jd_parser import JobDescriptionParseResult
from app.services.embedding_service import embedding_service
from app.utils.logger import get_logger

logger = get_logger(__name__)


def save_job_description(
    original_text: str,
    result: JobDescriptionParseResult,
    job_id=None,
) -> None:
    try:
        db = SessionLocal()
        try:
            data = result.response
            job = JobDescription(
                id=job_id,
                original_text=original_text,
                job_title=data.job_title,
                company_name=result.company_name,
                location=result.location,
                employment_type=data.employment_type,
                salary_min=result.salary_min,
                salary_max=result.salary_max,
                salary_currency=result.salary_currency,
                experience_min=result.experience_min,
                experience_max=result.experience_max,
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

            # Generate embedding
            try:
                parts = []
                if data.job_title:
                    parts.append(data.job_title)
                if data.industry:
                    parts.append(data.industry)
                if data.location:
                    parts.append(data.location)
                if result.summary:
                    parts.append(result.summary)
                if data.experience_required:
                    parts.extend(data.experience_required)
                if data.responsibilities:
                    parts.extend(data.responsibilities)
                for s in data.technical_skills + data.soft_skills:
                    parts.append(s)
                for c in data.certifications_required + data.certifications_preferred:
                    parts.append(c)
                for edu in data.education:
                    parts.append(edu)
                if data.keywords:
                    parts.extend(data.keywords)
                if data.preferred_skills:
                    parts.extend(data.preferred_skills)

                embedding_text = " ".join(parts)
                embedding_vec = embedding_service.encode(embedding_text)
                if embedding_vec is not None:
                    stmt = update(JobDescription).where(JobDescription.id == job.id).values(embedding=embedding_vec)
                    db.execute(stmt)
                    db.commit()
                    logger.debug(f"Embedding stored for job {job.id}")
                else:
                    logger.warning(f"Embedding skipped for job {job.id} (encode returned None)")
            except Exception as e:
                logger.warning(f"Embedding generation failed for job {job.id} (non-fatal): {e}")
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to save job description to database: {e}", exc_info=True)
