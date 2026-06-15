# Semantic Resume Matching — Design Spec

> **Goal:** Add end-to-end semantic resume matching between the doctor resume parser (ai-service) and the job description parser (ai-service_2), sharing the same PostgreSQL/Neon database.

**Architecture:** Embedding columns on `parsed_resumes` and `job_descriptions`, singleton `sentence-transformers` model (`BAAI/bge-small-en-v1.5`), embeddings generated during background save tasks, and a `POST /ai/match-resumes` endpoint in ai-service_2 that uses pgvector cosine similarity + hybrid ranking.

**Tech Stack:** pgvector, sentence-transformers, SQLAlchemy ORM, FastAPI, PostgreSQL/Neon

---

## 1. Shared Database

Both services connect to the same PostgreSQL database (same `DATABASE_URL`). All tables (`parsed_resumes`, `personal_info`, `education`, `experience`, `work_history`, `resume_skills`, `resume_certifications`, `resume_languages`, `job_descriptions`, `job_skills`, `job_education_requirements`, `job_certifications`, `job_responsibilities`) coexist in the same database on Neon.

## 2. Embedding Model

- **Model:** `BAAI/bge-small-en-v1.5`
- **Dimensions:** 384
- **Normalization:** Unit vector (cosine similarity = dot product)
- **Loading:** Singleton, lazy-loaded on first `encode()` call
- **Fallback:** If model fails to load, embeddings are skipped (non-fatal — resume/JD still saved)

## 3. Database Changes

### 3a. pgvector Extension

Added to `init_db()` in both services: `CREATE EXTENSION IF NOT EXISTS vector`

### 3b. Resume Service (ai-service) — `parsed_resumes` table

| Column | Type | Notes |
|--------|------|-------|
| `embedding` | `vector(384)` | nullable, generated during background save |

HNSW index: `CREATE INDEX IF NOT EXISTS idx_parsed_resumes_embedding ON parsed_resumes USING hnsw (embedding vector_cosine_ops)`

### 3c. JD Service (ai-service_2) — `job_descriptions` table

| Column | Type | Notes |
|--------|------|-------|
| `embedding` | `vector(384)` | nullable, generated during background save |

HNSW index: `CREATE INDEX IF NOT EXISTS idx_job_descriptions_embedding ON job_descriptions USING hnsw (embedding vector_cosine_ops)`

## 4. Embedding Text Construction

### 4a. Resume Embedding Text

Concatenated from (fields joined by spaces):
- Specialization (from `experience` table)
- Current designation (from `experience` table)
- Current hospital (from `experience` table)
- Total experience years as text
- All work history entries (designation + employer from `work_history`)
- All education entries (degree + specialization + college from `education`)
- All skills (from `resume_skills`)
- All certifications (from `resume_certifications`)
- All languages (from `resume_languages`)
- City + state (from `personal_info`)

### 4b. JD Embedding Text

Concatenated from:
- Job title
- Industry
- Location
- Summary (if present)
- Requirements list (JSON decoded)
- All responsibilities
- All skills (technical + soft)
- All certifications
- All education requirements
- All keywords

## 5. Embedding Generation (Background Save)

### 5a. In ai-service (`resume_storage.py`)

After inserting all resume rows and committing, generate embedding from the parsed data, update `parsed_resumes.embedding` in a separate transaction.

```python
embedding_text = build_resume_embedding_text(data)
embedding = embedding_service.encode(embedding_text)
db.execute(update(ParsedResume).where(ParsedResume.id == resume.id).values(embedding=embedding))
db.commit()
```

### 5b. In ai-service_2 (`jd_storage.py`)

After inserting all JD rows and committing, generate embedding from the parsed data, update `job_descriptions.embedding`.

```python
embedding_text = build_jd_embedding_text(data, result)
embedding = embedding_service.encode(embedding_text)
db.execute(update(JobDescription).where(JobDescription.id == job.id).values(embedding=embedding))
db.commit()
```

## 6. Resume Models in ai-service_2

Read-only SQLAlchemy models mapping to the existing resume tables, so the matching endpoint can query them. Added to `app/models.py`:

- `ParsedResumeRef` → `parsed_resumes`
- `PersonalInfoRef` → `personal_info`
- `EducationRef` → `education`
- `ExperienceRef` → `experience`
- `WorkHistoryRef` → `work_history`
- `ResumeSkillRef` → `resume_skills`
- `ResumeCertificationRef` → `resume_certifications`
- `ResumeLanguageRef` → `resume_languages`

## 7. Matching Endpoint

### Request

```json
POST /ai/match-resumes
{
    "job_id": "uuid",
    "top_k": 10
}
```

### Response

```json
{
    "job": { /* job description summary */ },
    "matches": [
        {
            "resume_id": "uuid",
            "candidate_name": "Dr. Name",
            "overall_score": 0.87,
            "breakdown": {
                "semantic_similarity": 0.92,
                "skill_overlap": 0.78,
                "experience_fit": 1.0,
                "specialization_match": 1.0,
                "location_match": 0.0
            },
            "candidate_details": {
                "personal_info": { ... },
                "specialization": "Cardiology",
                "experience_years": 8.5,
                "skills": ["...", "..."],
                "certifications": ["...", "..."],
                "location": "Mumbai, India"
            }
        }
    ],
    "total_candidates": 45
}
```

### Hybrid Ranking Algorithm

```
for each candidate resume:
    semantic = cosine_sim(jd_embedding, resume_embedding)
    skills = jaccard(jd_skills + jd_certs, resume_skills + resume_certs)
    experience = 1.0 if resume_years in [jd_exp_min, jd_exp_max]
                 else max(0, 1 - |resume_years - midpoint| / range)
    spec = 1.0 if resume_specialization overlaps jd_department/industry else 0
    location = 1.0 if resume_city/state appears in jd_location else 0

    score = 0.40 * semantic + 0.30 * skills + 0.15 * experience + 0.10 * spec + 0.05 * location
```

## 8. New Files

| File | Purpose |
|------|---------|
| `ai-service_2/app/services/embedding_service.py` | Singleton embedding service |
| `ai-service_2/app/services/matching_engine.py` | Hybrid ranking engine |
| `ai-service_2/app/routes/matching.py` | Match endpoint route |
| `ai-service_2/app/schemas/matching.py` | Pydantic schemas for matching |

## 9. Modified Files

| File | Change |
|------|--------|
| `ai-service/app/models.py` | Add `embedding Vector(384)` column to `ParsedResume` |
| `ai-service/app/database.py` | Add `CREATE EXTENSION IF NOT EXISTS vector` to `init_db()` |
| `ai-service/app/services/resume_storage.py` | Generate + store embedding after save |
| `ai-service/requirements.txt` | Add `pgvector>=0.2.5`, `sentence-transformers>=3.0.0` |
| `ai-service_2/app/models.py` | Add `embedding` to `JobDescription`, add resume reference models |
| `ai-service_2/app/database.py` | Add vector extension and HNSW index migrations |
| `ai-service_2/app/services/jd_storage.py` | Generate + store embedding after save |
| `ai-service_2/app/main.py` | Register matching router |
| `ai-service_2/requirements.txt` | Add `pgvector>=0.2.5`, `sentence-transformers>=3.0.0` |

## 10. Error Handling

- Embedding generation failure: log warning, do NOT fail the save
- Model load failure: log error, all embeddings skipped, matching falls back to keyword-only
- Missing embeddings in DB: matching endpoint returns 0 semantic score for those candidates (no crash)
- pgvector not available: migration logs warning, matching endpoint returns 400

## 11. Testing

- Unit tests for embedding text construction (both resume and JD)
- Unit tests for hybrid ranking formula
- Integration test for matching endpoint
- Test with known resumes and JD in the database
