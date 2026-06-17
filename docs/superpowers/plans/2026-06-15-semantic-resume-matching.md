# Semantic Resume Matching Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add semantic resume matching between the doctor resume parser (ai-service) and the JD parser (ai-service_2) using pgvector cosine similarity + hybrid ranking.

**Architecture:** Embedding columns on `parsed_resumes` and `job_descriptions`, singleton `sentence-transformers` model (`BAAI/bge-small-en-v1.5`), embeddings generated during background save tasks, matching endpoint in ai-service_2 that queries both table sets via pgvector + hybrid reranking.

**Tech Stack:** pgvector, sentence-transformers (bge-small-en-v1.5, 384d), SQLAlchemy ORM, FastAPI, PostgreSQL/Neon

---

## File Structure

### ai-service (Resume Parser) — 4 files changed

| File | Action | Purpose |
|------|--------|---------|
| `requirements.txt` | Modify | Add `pgvector>=0.2.5`, `sentence-transformers>=3.0.0` |
| `app/database.py` | Modify | Add `CREATE EXTENSION IF NOT EXISTS vector` to `init_db()` |
| `app/models.py` | Modify | Add `embedding` column to `ParsedResume` |
| `app/services/embedding_service.py` | Create | Singleton embedding service |
| `app/services/resume_storage.py` | Modify | Generate + store embedding after commit |

### ai-service_2 (JD Parser) — 9 files changed

| File | Action | Purpose |
|------|--------|---------|
| `requirements.txt` | Modify | Add `pgvector>=0.2.5`, `sentence-transformers>=3.0.0` |
| `app/database.py` | Modify | Add vector extension and HNSW index migrations |
| `app/models.py` | Modify | Add `embedding` to `JobDescription`, add resume ref models |
| `app/services/embedding_service.py` | Create | Singleton embedding service |
| `app/services/jd_storage.py` | Modify | Generate + store embedding after commit |
| `app/services/matching_engine.py` | Create | Hybrid ranking logic |
| `app/schemas/matching.py` | Create | Pydantic schemas for matching |
| `app/routes/matching.py` | Create | Matching route |
| `app/main.py` | Modify | Register matching router |

---

### Task 1: ai-service — Add dependencies

**Files:**
- Modify: `D:\resume parser\ai-service\requirements.txt`

- [ ] **Step: Add pgvector and sentence-transformers**

Edit `D:\resume parser\ai-service\requirements.txt` to append two new lines:

```
pgvector>=0.2.5
sentence-transformers>=3.0.0
```

After edit, the full file should be:

```
fastapi>=0.110.0
uvicorn>=0.28.0
python-multipart>=0.0.9
pydantic>=2.6.0
pydantic-settings>=2.2.0
google-generativeai>=0.4.0
pymupdf>=1.23.25
python-docx>=1.1.0
python-dotenv>=1.0.1
pytesseract>=0.3.10
pdf2image>=1.17.0
Pillow>=10.2.0
jinja2>=3.1.3
spacy>=3.8.0
sqlalchemy>=2.0.0
psycopg2-binary>=2.9.0
pgvector>=0.2.5
sentence-transformers>=3.0.0
```

---

### Task 2: ai-service — Add vector extension to database.py and embedding column to models.py

**Files:**
- Modify: `D:\resume parser\ai-service\app\database.py`
- Modify: `D:\resume parser\ai-service\app\models.py`

- [ ] **Step: Add vector extension and import to database.py**

Edit `D:\resume parser\ai-service\app\database.py`:

Add import for `text` from sqlalchemy:
```python
from sqlalchemy import create_engine, text
```

Modify `init_db()` to run `CREATE EXTENSION IF NOT EXISTS vector` before `create_all`:

```python
def init_db():
    """Create all tables using a direct (non-pooled) connection."""
    direct_engine = create_engine(_direct_url())
    try:
        with direct_engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
        Base.metadata.create_all(bind=direct_engine)
    finally:
        direct_engine.dispose()
```

- [ ] **Step: Add embedding column to ParsedResume model**

Edit `D:\resume parser\ai-service\app\models.py`:

Add import for `VECTOR` from pgvector:
```python
from pgvector.sqlalchemy import Vector
```

Add the `embedding` column to `ParsedResume`:
```python
class ParsedResume(Base):
    __tablename__ = "parsed_resumes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(255), nullable=False)
    created_at = Column(Text, nullable=False)
    embedding = Column(Vector(384), nullable=True)
```

---

### Task 3: ai-service — Create embedding service

**Files:**
- Create: `D:\resume parser\ai-service\app\services\embedding_service.py`

- [ ] **Step: Create the singleton embedding service**

Create file with this content:

```python
import numpy as np
from typing import List, Optional
from app.utils.logger import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            logger.info("Loading embedding model 'BAAI/bge-small-en-v1.5'...")
            self._model = SentenceTransformer('BAAI/bge-small-en-v1.5')
            logger.info("Embedding model loaded successfully (384 dimensions)")
        return self._model

    def encode(self, text: str) -> Optional[List[float]]:
        try:
            model = self._load_model()
            embedding = model.encode(text, normalize_embeddings=True)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}", exc_info=True)
            return None

    def is_available(self) -> bool:
        try:
            self._load_model()
            return True
        except Exception:
            return False


embedding_service = EmbeddingService()
```

---

### Task 4: ai-service — Generate embedding in resume_storage.py

**Files:**
- Modify: `D:\resume parser\ai-service\app\services\resume_storage.py`

- [ ] **Step: Add embedding generation after commit**

Edit `D:\resume parser\ai-service\app\services\resume_storage.py`:

Add imports:
```python
from sqlalchemy import update
from app.models import ParsedResume
from app.services.embedding_service import embedding_service
```

After `db.commit()` (line 78), add embedding generation:
```python
            db.commit()
            logger.info(f"Saved parsed resume {resume.id} for file: {filename}")

            # Generate embedding asynchronously
            try:
                parts = []
                exp = data.experience
                if exp.specialization:
                    parts.append(exp.specialization)
                if exp.current_designation:
                    parts.append(exp.current_designation)
                if exp.current_hospital:
                    parts.append(exp.current_hospital)
                if exp.experience_years is not None:
                    parts.append(f"{exp.experience_years} years")
                for wh in exp.work_history:
                    if wh.designation:
                        parts.append(wh.designation)
                    if wh.employer:
                        parts.append(wh.employer)
                for edu in data.education:
                    if edu.degree:
                        parts.append(edu.degree)
                    if edu.specialization:
                        parts.append(edu.specialization)
                    if edu.college:
                        parts.append(edu.college)
                for skill in data.skills:
                    parts.append(skill)
                for cert in data.certifications:
                    parts.append(cert)
                for lang in data.languages:
                    parts.append(lang)
                pi = data.personal_info
                if pi:
                    if pi.city:
                        parts.append(pi.city)
                    if pi.state:
                        parts.append(pi.state)

                embedding_text = " ".join(parts)
                embedding_vec = embedding_service.encode(embedding_text)
                if embedding_vec is not None:
                    stmt = update(ParsedResume).where(ParsedResume.id == resume.id).values(embedding=embedding_vec)
                    db.execute(stmt)
                    db.commit()
                    logger.debug(f"Embedding stored for resume {resume.id}")
                else:
                    logger.warning(f"Embedding skipped for resume {resume.id} (encode returned None)")
            except Exception as e:
                logger.warning(f"Embedding generation failed for resume {resume.id} (non-fatal): {e}")
```

---

### Task 5: ai-service_2 — Add dependencies

**Files:**
- Modify: `D:\resume parser\ai-service_2\requirements.txt`

- [ ] **Step: Add pgvector and sentence-transformers**

Edit `D:\resume parser\ai-service_2\requirements.txt` to append:

```
pgvector>=0.2.5
sentence-transformers>=3.0.0
```

After edit, the full file should be:

```
fastapi>=0.110.0
uvicorn>=0.28.0
pydantic>=2.6.0
pydantic-settings>=2.2.0
google-generativeai>=0.4.0
python-dotenv>=1.0.1
spacy>=3.8.0
sqlalchemy>=2.0.0
psycopg2-binary>=2.9.0
pgvector>=0.2.5
sentence-transformers>=3.0.0
```

---

### Task 6: ai-service_2 — Add vector extension, migrations, embedding column, resume ref models

**Files:**
- Modify: `D:\resume parser\ai-service_2\app\database.py`
- Modify: `D:\resume parser\ai-service_2\app\models.py`

- [ ] **Step: Add vector extension + HNSW index migrations to database.py**

Edit `D:\resume parser\ai-service_2\app\database.py`.

Modify `init_db()` to add `CREATE EXTENSION IF NOT EXISTS vector` before `create_all`:

```python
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
```

Add vector migration statements to `_MIGRATIONS`:

```python
_MIGRATIONS = [
    # ...existing migrations...
    # vector embedding column for semantic search
    "ALTER TABLE job_descriptions ADD COLUMN IF NOT EXISTS embedding vector(384)",
    "ALTER TABLE parsed_resumes ADD COLUMN IF NOT EXISTS embedding vector(384)",
]
```

- [ ] **Step: Add HNSW index migration after the column additions**

Add after the ALTER TABLE statements in `_MIGRATIONS`:

```python
    # vector indexes (HNSW for approximate nearest neighbor)
    "CREATE INDEX IF NOT EXISTS idx_job_descriptions_embedding ON job_descriptions USING hnsw (embedding vector_cosine_ops)",
    "CREATE INDEX IF NOT EXISTS idx_parsed_resumes_embedding ON parsed_resumes USING hnsw (embedding vector_cosine_ops)",
```

Full `_MIGRATIONS` list after edits:

```python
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
    # vector embedding columns for semantic search
    "ALTER TABLE job_descriptions ADD COLUMN IF NOT EXISTS embedding vector(384)",
    "ALTER TABLE parsed_resumes ADD COLUMN IF NOT EXISTS embedding vector(384)",
    # vector indexes (HNSW for approximate nearest neighbor)
    "CREATE INDEX IF NOT EXISTS idx_job_descriptions_embedding ON job_descriptions USING hnsw (embedding vector_cosine_ops)",
    "CREATE INDEX IF NOT EXISTS idx_parsed_resumes_embedding ON parsed_resumes USING hnsw (embedding vector_cosine_ops)",
]
```

- [ ] **Step: Add embedding column to JobDescription + resume ref models**

Edit `D:\resume parser\ai-service_2\app\models.py`.

Add import:
```python
from pgvector.sqlalchemy import Vector
```

Add `embedding` column to `JobDescription`:
```python
class JobDescription(Base):
    __tablename__ = "job_descriptions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    original_text = Column(Text, nullable=False)
    job_title = Column(String(300), nullable=True)
    # ...existing columns...
    created_at = Column(Text, nullable=False)
    embedding = Column(Vector(384), nullable=True)
```

Add resume reference models at the end of the file (below `JobResponsibility`):

```python
# ── Resume Reference Models (read-only, map to ai-service tables) ──────────────


class ParsedResumeRef(Base):
    __tablename__ = "parsed_resumes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(255), nullable=False)
    created_at = Column(Text, nullable=False)
    embedding = Column(Vector(384), nullable=True)

    personal_info = relationship("PersonalInfoRef", uselist=False, back_populates="resume")
    education = relationship("EducationRef", back_populates="resume")
    experience = relationship("ExperienceRef", uselist=False, back_populates="resume")
    skills = relationship("ResumeSkillRef", back_populates="resume")
    certifications = relationship("ResumeCertificationRef", back_populates="resume")
    languages = relationship("ResumeLanguageRef", back_populates="resume")


class PersonalInfoRef(Base):
    __tablename__ = "personal_info"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    prefix = Column(String(20), nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)

    resume = relationship("ParsedResumeRef", back_populates="personal_info")


class EducationRef(Base):
    __tablename__ = "education"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    degree = Column(String(100), nullable=True)
    specialization = Column(String(200), nullable=True)
    college = Column(String(300), nullable=True)
    start_year = Column(String(10), nullable=True)
    end_year = Column(String(10), nullable=True)

    resume = relationship("ParsedResumeRef", back_populates="education")


class ExperienceRef(Base):
    __tablename__ = "experience"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    specialization = Column(String(200), nullable=True)
    experience_years = Column(Float, nullable=True)
    current_designation = Column(String(300), nullable=True)
    current_hospital = Column(String(300), nullable=True)
    registration_number = Column(String(100), nullable=True)

    resume = relationship("ParsedResumeRef", back_populates="experience")
    work_history = relationship("WorkHistoryRef", back_populates="experience", cascade="all, delete-orphan")


class WorkHistoryRef(Base):
    __tablename__ = "work_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experience_id = Column(UUID(as_uuid=True), ForeignKey("experience.id", ondelete="CASCADE"), nullable=False)
    designation = Column(String(300), nullable=True)
    employer = Column(String(300), nullable=True)
    start_date = Column(String(50), nullable=True)
    end_date = Column(String(50), nullable=True)

    experience = relationship("ExperienceRef", back_populates="work_history")


class ResumeSkillRef(Base):
    __tablename__ = "resume_skills"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    skill = Column(String(200), nullable=False)

    resume = relationship("ParsedResumeRef", back_populates="skills")


class ResumeCertificationRef(Base):
    __tablename__ = "resume_certifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    certification = Column(String(300), nullable=False)

    resume = relationship("ParsedResumeRef", back_populates="certifications")


class ResumeLanguageRef(Base):
    __tablename__ = "resume_languages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("parsed_resumes.id", ondelete="CASCADE"), nullable=False)
    language = Column(String(100), nullable=False)

    resume = relationship("ParsedResumeRef", back_populates="languages")
```

---

### Task 7: ai-service_2 — Create embedding service

**Files:**
- Create: `D:\resume parser\ai-service_2\app\services\embedding_service.py`

Identical pattern to Task 3. Create file with this content:

```python
import numpy as np
from typing import List, Optional
from app.utils.logger import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            logger.info("Loading embedding model 'BAAI/bge-small-en-v1.5'...")
            self._model = SentenceTransformer('BAAI/bge-small-en-v1.5')
            logger.info("Embedding model loaded successfully (384 dimensions)")
        return self._model

    def encode(self, text: str) -> Optional[List[float]]:
        try:
            model = self._load_model()
            embedding = model.encode(text, normalize_embeddings=True)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}", exc_info=True)
            return None

    def is_available(self) -> bool:
        try:
            self._load_model()
            return True
        except Exception:
            return False


embedding_service = EmbeddingService()
```

---

### Task 8: ai-service_2 — Generate embedding in jd_storage.py

**Files:**
- Modify: `D:\resume parser\ai-service_2\app\services\jd_storage.py`

- [ ] **Step: Add embedding generation after commit**

Edit `D:\resume parser\ai-service_2\app\services\jd_storage.py`:

Add imports:
```python
import json
from sqlalchemy import update
from app.models import JobDescription
from app.services.embedding_service import embedding_service
```

After `db.commit()` (line 65), add embedding generation:

```python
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
```

---

### Task 9: ai-service_2 — Create matching schemas

**Files:**
- Create: `D:\resume parser\ai-service_2\app\schemas\matching.py`

- [ ] **Step: Create Pydantic schemas for the matching endpoint**

Create file with this content:

```python
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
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
```

---

### Task 10: ai-service_2 — Create matching engine

**Files:**
- Create: `D:\resume parser\ai-service_2\app\services\matching_engine.py`

- [ ] **Step: Create the hybrid ranking engine**

Create file with this content:

```python
import math
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, Text
from sqlalchemy.orm import joinedload
from sqlalchemy.sql import func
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
        # 1. Load the job description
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

        # 2. Get JD skills and certs for overlap scoring
        jd_skills, jd_certs, jd_exp_min, jd_exp_max = _get_jd_skills_certs(job_id)
        jd_all_skills = jd_skills | jd_certs

        # 3. Find candidates via pgvector if embedding available
        candidate_resumes = []
        if job.embedding is not None and embedding_service.is_available():
            try:
                vector = job.embedding
                if hasattr(vector, 'tolist'):
                    vector = vector.tolist()
                cosine_distance = ParsedResumeRef.embedding.cosine_distance(vector)
                stmt = (
                    select(ParsedResumeRef, cosine_distance.label("distance"))
                    .where(ParsedResumeRef.embedding.isnot(None))
                    .order_by(cosine_distance)
                    .limit(top_k * 5)
                )
                rows = db.execute(stmt).all()
                for row, dist in rows:
                    sim = 1.0 - float(dist)
                    candidate_resumes.append((row, max(0.0, sim)))
                logger.info(f"pgvector found {len(candidate_resumes)} candidates for job {job_id}")
            except Exception as e:
                logger.warning(f"pgvector search failed, falling back to all candidates: {e}")
                candidate_resumes = []
        else:
            logger.info("No JD embedding or model unavailable, using all candidates")

        if not candidate_resumes:
            all_resumes = db.query(ParsedResumeRef).all()
            candidate_resumes = [(r, 0.0) for r in all_resumes]

        # 4. Score each candidate
        results = []
        for resume, semantic_sim in candidate_resumes:
            db.expunge(resume)
            # Eager load all relationships
            full_resume = db.query(ParsedResumeRef).options(
                joinedload(ParsedResumeRef.personal_info),
                joinedload(ParsedResumeRef.experience).joinedload(ExperienceRef.work_history),
                joinedload(ParsedResumeRef.education),
                joinedload(ParsedResumeRef.skills),
                joinedload(ParsedResumeRef.certifications),
                joinedload(ParsedResumeRef.languages),
            ).filter(ParsedResumeRef.id == resume.id).first()

            if not full_resume:
                continue

            pi = full_resume.personal_info
            exp = full_resume.experience

            # Skill overlap
            resume_skills = set(s.skill.lower() for s in full_resume.skills if s.skill)
            resume_certs = set(c.certification.lower() for c in full_resume.certifications if c.certification)
            resume_all_skills = resume_skills | resume_certs
            skill_score = _jaccard_similarity(jd_all_skills, resume_all_skills)

            # Experience fit
            exp_years = exp.experience_years if exp else None
            exp_score = _experience_fit(exp_years, jd_exp_min, jd_exp_max)

            # Specialization match
            spec_score = 0.0
            if exp and exp.specialization and job.industry:
                spec_lower = exp.specialization.lower()
                ind_lower = job.industry.lower()
                if spec_lower in ind_lower or ind_lower in spec_lower:
                    spec_score = 1.0
                elif jd_skills:
                    if any(s in spec_lower for s in jd_skills) or any(spec_lower in s for s in jd_skills):
                        spec_score = 0.75

            # Location match
            loc_score = _location_match(
                pi.city if pi else None,
                pi.state if pi else None,
                job.location
            )

            # Weighted overall score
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

            education_strs = []
            for e in full_resume.education:
                if e.degree:
                    education_strs.append(e.degree)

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

        # 5. Sort by overall score descending, take top_k
        results.sort(key=lambda r: r.overall_score, reverse=True)
        top_results = results[:top_k]

        return top_results, job_summary, len(results)
    finally:
        db.close()
```

---

### Task 11: ai-service_2 — Create matching route

**Files:**
- Create: `D:\resume parser\ai-service_2\app\routes\matching.py`

- [ ] **Step: Create the match endpoint**

Create file with this content:

```python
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
```

---

### Task 12: ai-service_2 — Register matching router in main.py

**Files:**
- Modify: `D:\resume parser\ai-service_2\app\main.py`

- [ ] **Step: Import and register the matching router**

Edit `D:\resume parser\ai-service_2\app\main.py`.

Add import after line 11 (`from app.routes import parser`):
```python
from app.routes import matching
```

Add router registration after line 38 (`app.include_router(parser.router)`):
```python
app.include_router(matching.router)
```

---

### Task 13: Write and run tests

**Files:**
- Create: `D:\resume parser\ai-service_2\tests\test_matching_engine.py`

- [ ] **Step: Write unit tests for matching engine functions**

Create file with this content:

```python
import pytest
from app.services.matching_engine import (
    _cosine_similarity,
    _jaccard_similarity,
    _experience_fit,
    _location_match,
)


class TestSimilarityFunctions:

    def test_cosine_identical(self):
        v = [0.1, 0.2, 0.3]
        assert _cosine_similarity(v, v) == pytest.approx(1.0, abs=1e-6)

    def test_cosine_orthogonal(self):
        a = [1.0, 0.0]
        b = [0.0, 1.0]
        assert _cosine_similarity(a, b) == pytest.approx(0.0, abs=1e-6)

    def test_cosine_empty(self):
        assert _cosine_similarity([], [1.0]) == 0.0
        assert _cosine_similarity([1.0], []) == 0.0
        assert _cosine_similarity([], []) == 0.0

    def test_jaccard_identical(self):
        a = {"a", "b", "c"}
        assert _jaccard_similarity(a, a) == pytest.approx(1.0)

    def test_jaccard_half(self):
        a = {"a", "b", "c"}
        b = {"a", "b", "d"}
        assert _jaccard_similarity(a, b) == pytest.approx(0.5)

    def test_jaccard_empty(self):
        assert _jaccard_similarity(set(), {"a"}) == 0.0
        assert _jaccard_similarity({"a"}, set()) == 0.0
        assert _jaccard_similarity(set(), set()) == 0.0


class TestExperienceFit:

    def test_within_range(self):
        assert _experience_fit(5.0, 3.0, 8.0) == pytest.approx(1.0)

    def test_below_range(self):
        score = _experience_fit(1.0, 3.0, 8.0)
        assert 0.0 <= score < 1.0

    def test_above_range(self):
        score = _experience_fit(15.0, 3.0, 8.0)
        assert 0.0 <= score < 1.0

    def test_no_exp(self):
        assert _experience_fit(None, 3.0, 8.0) == 0.0

    def test_no_range(self):
        assert _experience_fit(5.0, None, None) == 0.5


class TestLocationMatch:

    def test_city_in_location(self):
        assert _location_match("Mumbai", None, "Mumbai, India") == 1.0

    def test_state_in_location(self):
        assert _location_match(None, "Maharashtra", "Mumbai, Maharashtra") == 0.75

    def test_no_match(self):
        assert _location_match("Delhi", None, "Mumbai, India") == 0.0

    def test_no_location(self):
        assert _location_match("Mumbai", None, None) == 0.5

    def test_no_resume_location(self):
        assert _location_match(None, None, "Mumbai, India") == 0.0
```

- [ ] **Step: Run the tests**

Run:
```bash
cd "D:\resume parser\ai-service_2" && python -m pytest tests/test_matching_engine.py -v
```

Expected: 14 tests pass.

---

### Task 14: Run all existing tests to confirm no regressions

**Files:**
- No file changes

- [ ] **Step: Run all existing tests**

Run:
```bash
cd "D:\resume parser\ai-service_2" && python -m pytest tests/ -v
```

Expected: All previous tests + new matching tests pass.

Also run ai-service tests:
```bash
cd "D:\resume parser\ai-service" && python -m pytest tests/ -v
```

Expected: All existing tests pass (no regressions from model/column changes).
