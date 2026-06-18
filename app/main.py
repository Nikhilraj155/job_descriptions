import os
import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from dotenv import load_dotenv

load_dotenv()

from app.routes import matching, parser
from app.utils.logger import get_logger
from app.utils.json_sanitizer import JSONControlCharSanitizer
from app.database import init_db
from app.services.embedding_service import embedding_service

logger = get_logger(__name__)

app = FastAPI(
    title="Job Description Parser AI Service",
    description=(
        "Microservice to parse and extract structured fields from job descriptions "
        "using spaCy, regex, and LLM-assisted extraction. Designed for compatibility "
        "with the AI Recruitment System's Matching Engine (Module 3)."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(parser.router)
app.include_router(matching.router)

app.add_middleware(JSONControlCharSanitizer)


@app.on_event("startup")
async def on_startup():
    logger.info("Initializing database tables for Job Description Parser...")
    try:
        init_db()
        logger.info("Database tables created successfully.")
    except Exception as e:
        logger.warning(f"Database initialization failed (non-fatal): {e}")

    logger.info("Preloading embedding model...")
    try:
        embedding_service.is_available()
        logger.info("Embedding model preloaded successfully.")
    except Exception as e:
        logger.warning(f"Embedding model preload failed (non-fatal): {e}")


@app.get("/health", status_code=status.HTTP_200_OK, tags=["Health"])
async def health_check():
    spacy_loaded = False
    try:
        import spacy
        spacy_loaded = bool(spacy.util.get_installed_models())
    except Exception:
        pass

    gemini_configured = bool(os.getenv("GEMINI_API_KEY"))

    return {
        "status": "healthy",
        "service": "job-description-parser",
        "version": "2.0.0",
        "spacy_model_installed": spacy_loaded,
        "llm_configured": gemini_configured,
    }


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.error(f"Validation failed for request {request.url.path}: {exc.errors()}")

    def safe_serialize(obj):
        if isinstance(obj, bytes):
            return repr(obj)
        if isinstance(obj, dict):
            return {k: safe_serialize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [safe_serialize(v) for v in obj]
        return obj

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Validation Error",
            "message": "The request payload failed schema validation.",
            "details": safe_serialize(exc.errors()),
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.critical(
        f"Unhandled exception on {request.method} {request.url.path}: {str(exc)}",
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal Server Error",
            "message": "An unexpected error occurred on the server.",
            "details": str(exc) if os.getenv("LOG_LEVEL") == "DEBUG" else None,
        },
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8001"))
    logger.info(f"Starting Job Description Parser Microservice on port {port}...")
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=True)
