import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from app.utils.logger import get_logger

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set.")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()

logger = get_logger(__name__)

_MIGRATIONS = [
    # job_descriptions: new columns added in schema v2
    "ALTER TABLE job_descriptions ADD COLUMN IF NOT EXISTS industry VARCHAR(100)",
    "ALTER TABLE job_descriptions ADD COLUMN IF NOT EXISTS requirements TEXT",
    "ALTER TABLE job_descriptions ADD COLUMN IF NOT EXISTS keywords TEXT",
    # job_skills: category column for technical/soft split
    "ALTER TABLE job_skills ADD COLUMN IF NOT EXISTS category VARCHAR(20)",
    # job_education_requirements: renamed field -> required, changed type
    "ALTER TABLE job_education_requirements ADD COLUMN IF NOT EXISTS required BOOLEAN DEFAULT TRUE",
    # job_certifications: renamed certification -> name, added required
    "ALTER TABLE job_certifications ADD COLUMN IF NOT EXISTS name VARCHAR(300)",
    "ALTER TABLE job_certifications ADD COLUMN IF NOT EXISTS required BOOLEAN DEFAULT TRUE",
    # resume_certifications: add certification column (table predates ai-service model)
    "ALTER TABLE resume_certifications ADD COLUMN IF NOT EXISTS certification VARCHAR(300)",
    # vector embedding columns for semantic search
    "ALTER TABLE job_descriptions ADD COLUMN IF NOT EXISTS embedding vector(384)",
    "ALTER TABLE parsed_resumes ADD COLUMN IF NOT EXISTS embedding vector(384)",
    # vector indexes (HNSW for approximate nearest neighbor)
    "CREATE INDEX IF NOT EXISTS idx_job_descriptions_embedding ON job_descriptions USING hnsw (embedding vector_cosine_ops)",
    "CREATE INDEX IF NOT EXISTS idx_parsed_resumes_embedding ON parsed_resumes USING hnsw (embedding vector_cosine_ops)",
]


def _direct_url() -> str:
    url = DATABASE_URL
    url = url.replace("-pooler", "")
    if "?sslmode=require" in url and "pooler" not in url:
        url = url.replace("?sslmode=require&channel_binding=require", "?sslmode=require")
    return url


def _run_migrations(engine):
    logger.info("Running schema migrations...")
    with engine.connect() as conn:
        for stmt in _MIGRATIONS:
            try:
                conn.execute(text(stmt))
                conn.commit()
                logger.debug(f"Migration OK: {stmt[:60]}...")
            except Exception as e:
                logger.warning(f"Migration skipped (likely already applied): {e}")
                conn.rollback()


def init_db():
    direct_engine = create_engine(_direct_url())
    try:
        with direct_engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
        Base.metadata.create_all(bind=direct_engine)
        _run_migrations(direct_engine)
    finally:
        direct_engine.dispose()


def get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
