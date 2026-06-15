from fastapi import APIRouter, HTTPException, status
from uuid import UUID

from app.schemas.matching import MatchRequest, MatchResponse
from app.services.matching_engine import match_resumes
from app.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/ai", tags=["Resume Matching"])


@router.post(
    "/match-resumes",
    response_model=MatchResponse,
    status_code=status.HTTP_200_OK,
    summary="Match Resumes to Job Description",
    description=(
        "Find the best doctor candidates for a given job description using "
        "semantic similarity (pgvector), skill overlap, experience fit, "
        "specialization match, and location match."
    ),
)
async def match_resumes_endpoint(request: MatchRequest):
    try:
        matches, job_summary, total = match_resumes(request.job_id, request.top_k)

        if job_summary is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Job description with ID '{request.job_id}' not found.",
            )

        return MatchResponse(
            job=job_summary,
            matches=matches,
            total_candidates=total,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.critical(f"Resume matching failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Matching failed: {str(e)}",
        )
