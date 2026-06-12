# Job Description Parser AI Microservice (Module 2)

A production-ready AI-powered job description parsing microservice built with **FastAPI**, **spaCy**, **regex**, and optional **Google Gemini 2.5 Flash** LLM extraction. Part of the AI Recruitment System, this module extracts structured fields from raw job descriptions for downstream matching against parsed resumes (Module 1).

---

## Tech Stack

- **Language**: Python 3.10+
- **Framework**: FastAPI (Pydantic v2 validation)
- **NLP**: spaCy (`en_core_web_sm`) for NER
- **LLM** (optional): Google Gemini 2.5 Flash
- **Server**: Uvicorn
- **Database**: PostgreSQL (via Neon) with SQLAlchemy

---

## Folder Structure

```
ai-service_2/
├── app/
│   ├── main.py                  # Application bootstrap, health check, error handlers
│   ├── database.py              # SQLAlchemy engine, session & table initialization
│   ├── models.py                # ORM models for PostgreSQL
│   ├── routes/
│   │   └── parser.py            # /ai/parse-job-description endpoint
│   ├── services/
│   │   ├── jd_parser.py         # Core parsing orchestration (regex + LLM merge)
│   │   ├── spacy_parser.py      # spaCy NER for organizations, locations, dates
│   │   ├── skill_extractor.py   # Keyword-based skill, certification, education extraction
│   │   ├── experience_extractor.py  # Experience range extraction from text
│   │   ├── salary_parser.py     # Salary range & currency detection
│   │   └── jd_storage.py        # Persists parsed JDs to PostgreSQL
│   ├── schemas/
│   │   └── job_description.py   # Pydantic request/response schemas
│   ├── constants/
│   │   └── job_constants.py     # Skill lists, degree keywords, job titles
│   ├── prompts/
│   │   └── jd_prompt.py         # LLM extraction system prompt
│   └── utils/
│       └── logger.py            # Custom formatted console logger
├── tests/                       # Unit tests
├── requirements.txt             # Package dependencies
├── .env.example                 # Environment variable template
└── README.md                    # This file
```

---

## Database Schema

The following normalized tables are created automatically on startup:

| Table | Description |
|-------|-------------|
| `job_descriptions` | Root record per parsed JD with title, company, location, salary, experience |
| `job_skills` | Required and preferred skills (boolean `is_required` column) |
| `job_education_requirements` | Required degrees and fields of study |
| `job_certifications` | Required certifications |
| `job_responsibilities` | Key responsibility descriptions |

The original job description text is stored in `job_descriptions.original_text` for future reprocessing.

---

## Setup & Running

### 1. Create Virtual Environment

```bash
cd ai-service_2
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### 3. Configure Environment

Copy `.env.example` to `.env` and configure:

```env
PORT=8001
LOG_LEVEL=INFO
GEMINI_API_KEY=AIzaSyYourActualAPIKeyHere
DATABASE_URL=postgresql://user:password@host:port/dbname?sslmode=require
```

### 4. Launch

```bash
python -m app.main
```

Service runs at `http://localhost:8001`.

---

## API Documentation

### Health Check

```
GET /health
```

Response:
```json
{
  "status": "healthy",
  "service": "job-description-parser",
  "version": "2.0.0",
  "spacy_model_installed": true,
  "llm_configured": true
}
```

### Parse Job Description

```
POST /ai/parse-job-description
Content-Type: application/json
```

**Request Body:**
```json
{
  "job_description_text": "We are looking for a Senior Software Engineer... (full JD text)"
}
```

**Response:**
```json
{
  "job_title": "Senior Software Engineer",
  "company_name": "Tech Corp",
  "location": "San Francisco, CA",
  "employment_type": "Full-time",
  "salary_range": {
    "min": 150000.0,
    "max": 200000.0,
    "currency": "USD"
  },
  "experience_required": {
    "min_years": 5.0,
    "max_years": 8.0
  },
  "required_skills": [
    "Python", "JavaScript", "AWS", "Docker"
  ],
  "preferred_skills": [
    "Kubernetes", "GraphQL"
  ],
  "education_requirements": [
    {"degree": "Bachelor's", "field": "Computer Science"}
  ],
  "certifications": [
    "AWS Certified"
  ],
  "responsibilities": [
    "Design and implement scalable microservices",
    "Mentor junior engineers"
  ],
  "summary": "We are seeking a Senior Software Engineer to join our platform team..."
}
```

---

## Sample cURL Request

```bash
curl -X 'POST' \
  'http://localhost:8001/ai/parse-job-description' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
    "job_description_text": "We are looking for a Senior Software Engineer with 5+ years of experience in Python and AWS. Must have strong knowledge of Docker and Kubernetes. Preferred: GraphQL experience. Location: San Francisco, CA. Full-time. Salary range: $150,000 - $200,000. Bachelor'\''s degree in Computer Science required."
  }'
```

---

## Architecture & Matching Engine Compatibility

Module 2 is designed for seamless integration with Module 3 (Matching Engine):

- **Skill names** in `job_skills` use the same vocabulary as Module 1's `resume_skills` for direct string matching
- **Experience ranges** enable boolean checks against parsed candidate experience
- **Education requirements** map to Module 1's education entries by degree and field
- **Certifications** use consistent naming across both modules
- The `is_required` boolean on `job_skills` enables weighted matching (required vs. preferred)
- The `original_text` column preserves the raw JD for future semantic/embedding-based matching

---

## Error Handling

| Status | Description |
|--------|-------------|
| `400 Bad Request` | Text too short or exceeds maximum length |
| `422 Unprocessable Entity` | Request body fails schema validation |
| `500 Internal Server Error` | Unexpected server error |

---

## Future Enhancements

- Vector embedding generation for semantic skill matching
- Automated synonym/ontology expansion for skill taxonomies
- Multi-language JD support
- Batch JD processing endpoint
