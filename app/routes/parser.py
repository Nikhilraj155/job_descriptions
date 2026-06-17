import uuid
from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from app.schemas.job_description import (
    JobDescriptionParseRequest,
    MedicalJobDescriptionResponse,
)
from app.services.jd_parser import JobDescriptionParserService
from app.services.jd_storage import save_job_description
from app.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/ai", tags=["Job Description Parser"])
jd_parser_service = JobDescriptionParserService()


@router.post(
    "/parse-job-description",
    response_model=MedicalJobDescriptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Parse a Job Description",
    description=(
        "Submit a raw job description text to extract structured fields including "
        "job title, skills, experience, education, certifications, salary, and responsibilities."
    ),
)
async def parse_job_description(
    request: JobDescriptionParseRequest,
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    text = request.job_description_text.strip()

    if len(text) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job description text is too short. Minimum 10 characters required.",
        )

    if len(text) > 50000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job description text exceeds maximum length of 50,000 characters.",
        )

    try:
        logger.info("Processing job description parsing request")
        result = jd_parser_service.parse_job_description(text)

        job_id = uuid.uuid4()
        background_tasks.add_task(save_job_description, text, result, job_id)

        response = result.response
        response.job_id = str(job_id)
        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.critical(f"System failure while parsing job description: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while processing the job description: {str(e)}",
        )
