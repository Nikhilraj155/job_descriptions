import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List

from app.schemas.job_description import (
    JobDescriptionParseResponse,
    ExperienceRequirementSchema,
    EducationRequirementSchema,
    LicenseCertificationSchema,
    SkillCategorySchema,
)
from app.services.spacy_parser import SpacyParserService
from app.services.skill_extractor import SkillExtractorService
from app.services.experience_extractor import ExperienceExtractorService
from app.services.salary_parser import SalaryParserService
from app.constants.job_constants import (
    JOB_TITLE_KEYWORDS, EMPLOYMENT_TYPES, INDUSTRY_KEYWORDS,
    REQUIRED_CONTEXT_WORDS, PREFERRED_CONTEXT_WORDS, SOFT_SKILLS,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class JobDescriptionParseResult:
    response: JobDescriptionParseResponse
    company_name: Optional[str] = None
    location: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    summary: Optional[str] = None
    required_skills: List[str] = field(default_factory=list)
    preferred_skills: List[str] = field(default_factory=list)


class JobDescriptionParserService:
    def __init__(self):
        self.spacy_parser = SpacyParserService()
        self.skill_extractor = SkillExtractorService()
        self.experience_extractor = ExperienceExtractorService()
        self.salary_parser = SalaryParserService()

    def _extract_job_title(self, text: str) -> Optional[str]:
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        for line in lines[:5]:
            line_lower = line.lower()
            if line_lower.startswith("position") or line_lower.startswith("job title"):
                after = line.split(":", 1)[-1].strip() if ":" in line else line
                after = after.rstrip(".")
                if after and len(after) < 100:
                    return after

        for line in lines[:5]:
            matched_titles = []
            for title in JOB_TITLE_KEYWORDS:
                if re.search(rf"\b{re.escape(title)}\b", line, re.IGNORECASE):
                    matched_titles.append(title)
            if matched_titles:
                best = max(matched_titles, key=len)
                if len(line) < 60:
                    candidate = line.strip().rstrip(".")
                    for sep in [" at ", " - ", " – ", " | ", " — "]:
                        if sep in candidate:
                            candidate = candidate.split(sep)[0].strip()
                    if candidate:
                        return candidate
                else:
                    return best
        return None

    def _extract_industry(self, job_title: Optional[str]) -> Optional[str]:
        if not job_title:
            return None
        for industry, titles in INDUSTRY_KEYWORDS.items():
            for t in titles:
                if re.search(rf"\b{re.escape(t)}\b", job_title, re.IGNORECASE):
                    return industry
        return None

    def _extract_employment_type(self, text: str) -> Optional[str]:
        normalized = " ".join(text.split())
        for etype in EMPLOYMENT_TYPES:
            if re.search(rf"\b{re.escape(etype)}\b", normalized, re.IGNORECASE):
                return etype
        return None

    def _extract_location(self, text: str) -> Optional[str]:
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        for line in lines:
            line_lower = line.lower()
            if line_lower.startswith("location"):
                after = line.split(":", 1)[-1].strip() if ":" in line else line
                if after and len(after) < 100:
                    return after

        gpe = self.spacy_parser.extract_locations(text)
        for line in lines:
            line_lower = line.lower()
            if any(kw in line_lower for kw in ["location", "place of work"]):
                after = line.split(":", 1)[-1].strip() if ":" in line else line
                if after and len(after) < 100:
                    return after

        if gpe:
            return ", ".join(gpe)
        return None

    def _extract_company_name(self, text: str) -> Optional[str]:
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        for line in lines[:5]:
            line_lower = line.lower()
            if any(kw in line_lower for kw in ["company", "about us", "organization", "employer"]):
                after = line.split(":", 1)[-1].strip() if ":" in line else line
                after_clean = re.sub(r"^[:\s]+", "", after)
                if after_clean and len(after_clean) < 100 and "experience" not in after_clean.lower():
                    return after_clean

        orgs = self.spacy_parser.extract_organizations(text)
        valid_orgs = [o for o in orgs if o and len(o) >= 3 and not any(
            kw in o.lower() for kw in [
                "year", "experience", "degree", "council",
                "license", "registration", "job type", "location",
                "full-time", "part-time", "indore", "pradesh",
            ]) and not re.search(r'\d', o)
        ]
        if valid_orgs:
            return max(valid_orgs, key=len)
        return None

    def _extract_summary(self, text: str) -> Optional[str]:
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        for line in lines[:10]:
            line_lower = line.lower()
            if any(kw in line_lower for kw in ["about the role", "job summary", "overview", "about this position"]):
                parts = line.split(":", 1)
                if len(parts) > 1 and len(parts[1].strip()) > 20:
                    return parts[1].strip()

        for line in lines[:5]:
            if len(line) > 50 and not any(kw in line.lower() for kw in
                                          ["qualifications", "requirements", "skills", "responsibilities"]):
                if not line.lower().startswith(("position", "job title", "location", "job type")):
                    return line.strip()
        return None

    @staticmethod
    def _is_required_in_context(item: str, text: str) -> bool:
        lower_text = text.lower()
        lower_item = item.lower()
        for pref_word in PREFERRED_CONTEXT_WORDS:
            if pref_word in lower_text:
                context_pattern = rf"{re.escape(pref_word)}.{{0,100}}{re.escape(lower_item)}"
                if re.search(context_pattern, lower_text, re.DOTALL):
                    return False
        return True

    def _extract_requirements_list(self, text: str, job_title: Optional[str],
                                   education: List[dict], certs: List[dict],
                                   exp_min: Optional[float], exp_max: Optional[float]) -> List[str]:
        requirements = []

        for edu in education:
            degree = edu.get("degree")
            if degree:
                text_req = f"{degree} degree"
                if text_req not in requirements:
                    requirements.append(text_req)

        for cert in certs:
            name = cert.get("name", cert) if isinstance(cert, dict) else cert
            req_text = f"{name}"
            if req_text not in requirements:
                requirements.append(req_text)

        if exp_min is not None and exp_max is not None:
            requirements.append(f"{int(exp_min)}-{int(exp_max)} years of experience")
        elif exp_min is not None:
            requirements.append(f"At least {int(exp_min)} years of experience")

        lines = text.split("\n")
        in_req_section = False
        for line in lines:
            stripped = line.strip().lower()
            if any(h in stripped for h in ["requirements", "qualifications", "what we're looking for"]):
                in_req_section = True
                parts = line.split(":", 1)
                if len(parts) > 1 and len(parts[1].strip()) > 10:
                    req = parts[1].strip()
                    if req not in requirements:
                        requirements.append(req)
                continue

            if in_req_section:
                if stripped.startswith(("-", "\u2022", "*")):
                    cleaned = stripped.lstrip("-\u2022* ").strip()
                    if cleaned and len(cleaned) > 5:
                        req_text = cleaned[0].upper() + cleaned[1:]
                        if req_text not in requirements:
                            requirements.append(req_text)
                elif any(h in stripped for h in ["education", "skills", "benefits", "about you", "location"]):
                    in_req_section = False

        # Extract requirement phrases from prose
        req_patterns = [
            r"(?:should|must)\s+(?:hold|possess|have|be)\s+([\w\s]+?)(?:\s+with\s+[\w\s]+?)?(?:[,.]|$)",
            r"ideal\s+candidate\s+(?:should|will|must)\s+(?:hold|possess|have|be)\s+([\w\s]+?)(?:[,.]|$)",
            r"possess\s+(?:strong\s+|solid\s+)?([\w\s]+?)(?:[,.]|$)",
        ]
        seen = set(r.lower() for r in requirements)
        for pattern in req_patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                phrase = match.group(1).strip()
                if phrase and len(phrase) > 5 and len(phrase) < 80:
                    normalized = re.sub(r'\s+', ' ', phrase).strip().rstrip(".,;")
                    if any(art in normalized.lower().split() for art in ["a", "an", "the"]):
                        normalized = re.sub(r'^(a|an|the)\s+', '', normalized, flags=re.IGNORECASE)
                    normalized = normalized[0].upper() + normalized[1:] if normalized else normalized
                    nl = normalized.lower()
                    if nl not in seen and not any(nl in s or s in nl for s in seen):
                        requirements.append(normalized)
                        seen.add(nl)
                        parts = re.split(r"\s+and\s+", normalized, flags=re.IGNORECASE)
                        if len(parts) > 1:
                            for part in parts:
                                part = part.strip()
                                if part and part.lower() not in seen and len(part) > 3:
                                    requirements.append(part)
                                    seen.add(part.lower())

        final = []
        seen = set()
        for r in requirements:
            rl = r.lower()
            if any(rl == s or (len(r) >= len(s) and s in rl) or (len(s) > len(r) and rl in s) for s in seen):
                continue
            final.append(r)
            seen.add(rl)

        return final

    def _extract_keywords(self, job_title: Optional[str], technical: List[str],
                          soft: List[str], education: List[dict],
                          certs: List[dict]) -> List[str]:
        keywords = []
        if job_title:
            keywords.append(job_title)
        for s in technical + soft:
            if s not in keywords:
                keywords.append(s)
        for edu in education:
            d = edu.get("degree")
            if d and d not in keywords:
                keywords.append(d)
        for c in certs:
            name = c.get("name", c) if isinstance(c, dict) else c
            if name and name not in keywords:
                keywords.append(name)
        return keywords

    def _call_llm_extraction(self, text: str) -> Optional[Dict[str, Any]]:
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if not gemini_api_key:
            logger.info("GEMINI_API_KEY not set, skipping LLM extraction")
            return None
        try:
            from google import genai
            from google.genai import types
            from app.prompts.jd_prompt import JD_EXTRACTION_SYSTEM_PROMPT

            client = genai.Client(api_key=gemini_api_key)
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=text,
                config=types.GenerateContentConfig(
                    system_instruction=JD_EXTRACTION_SYSTEM_PROMPT,
                    temperature=0.1,
                    max_output_tokens=2048,
                ),
            )
            raw = response.text.strip()
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            return json.loads(raw)
        except ImportError:
            logger.warning("google-genai not installed, skipping LLM extraction")
        except Exception as e:
            logger.warning(f"LLM extraction failed (non-fatal): {e}")
        return None

    def parse_job_description(self, text: str) -> JobDescriptionParseResult:
        logger.info("Starting JD parse with open-source pipeline")
        normalized_text = " ".join(text.split())

        job_title = self._extract_job_title(text)
        industry = self._extract_industry(job_title)
        company_name = self._extract_company_name(text)
        location = self._extract_location(text)
        employment_type = self._extract_employment_type(text) or "Full-Time"
        summary = self._extract_summary(text)

        salary_min, salary_max, salary_currency = self.salary_parser.parse_salary(normalized_text)
        exp_min, exp_max = self.experience_extractor.extract_experience_range(normalized_text)

        technical_skills, soft_skills = self.skill_extractor.extract_skills_categorized(normalized_text)

        required_skills, preferred_skills = self.skill_extractor.extract_all_skills(normalized_text)

        certifications_raw = self.skill_extractor.extract_certifications(normalized_text)
        licenses_certs = self.skill_extractor.extract_licenses_certifications(normalized_text)

        education_raw = self.skill_extractor.extract_education(normalized_text)

        responsibilities = self.skill_extractor.extract_responsibilities(text)

        requirements_list = self._extract_requirements_list(
            text, job_title, education_raw, licenses_certs, exp_min, exp_max
        )
        keywords = self._extract_keywords(
            job_title, technical_skills, soft_skills, education_raw, licenses_certs
        )

        llm_result = self._call_llm_extraction(text)
        if llm_result:
            logger.info("LLM extraction succeeded, merging with regex results")
            job_title = llm_result.get("job_title") or job_title
            industry = llm_result.get("industry") or industry
            company_name = llm_result.get("company_name") or company_name
            location = llm_result.get("location") or location
            employment_type = llm_result.get("employment_type") or employment_type

            if not salary_min and llm_result.get("salary_min") is not None:
                salary_min = float(llm_result["salary_min"])
            if not salary_max and llm_result.get("salary_max") is not None:
                salary_max = float(llm_result["salary_max"])
            salary_currency = llm_result.get("salary_currency") or salary_currency

            if exp_min is None and llm_result.get("experience_min") is not None:
                exp_min = float(llm_result["experience_min"])
            if exp_max is None and llm_result.get("experience_max") is not None:
                exp_max = float(llm_result["experience_max"])

            llm_technical = [s for s in llm_result.get("technical_skills", []) if s]
            llm_soft = [s for s in llm_result.get("soft_skills", []) if s]
            existing_technical = set(s.lower() for s in technical_skills)
            existing_soft = set(s.lower() for s in soft_skills)
            for s in llm_technical:
                if s.lower() not in existing_technical:
                    technical_skills.append(s)
                    existing_technical.add(s.lower())
            for s in llm_soft:
                if s.lower() not in existing_soft:
                    soft_skills.append(s)
                    existing_soft.add(s.lower())

            llm_certs = [c for c in llm_result.get("licenses_certifications", []) if c]
            existing_cert_names = set(c.get("name", "").lower() for c in licenses_certs)
            for c in llm_certs:
                c_name = c.get("name", "") if isinstance(c, dict) else c
                if isinstance(c, str):
                    c_name = c
                if c_name.lower() not in existing_cert_names:
                    licenses_certs.append({"name": c_name, "required": True})
                    existing_cert_names.add(c_name.lower())

            llm_edu = [e for e in llm_result.get("education", []) if e]
            existing_edu_keys = set(
                (e.get("degree", "").lower(), e.get("required", True)) for e in education_raw
            )
            for e in llm_edu:
                key = (e.get("degree", "").lower(), e.get("required", True))
                if key not in existing_edu_keys:
                    education_raw.append({"degree": e.get("degree"), "required": e.get("required", True)})

            llm_resp = [r for r in llm_result.get("responsibilities", []) if r]
            existing_resp = set(r.lower().rstrip(".") for r in responsibilities)
            for r in llm_resp:
                if r.lower().rstrip(".") not in existing_resp:
                    responsibilities.append(r)

            llm_reqs = [r for r in llm_result.get("requirements", []) if r]
            existing_reqs = set(r.lower() for r in requirements_list)
            for r in llm_reqs:
                if r.lower() not in existing_reqs:
                    requirements_list.append(r)
                    existing_reqs.add(r.lower())

            llm_keywords = [k for k in llm_result.get("keywords", []) if k]
            existing_keywords = set(k.lower() for k in keywords)
            for k in llm_keywords:
                if k.lower() not in existing_keywords:
                    keywords.append(k)
                    existing_keywords.add(k.lower())

            summary = llm_result.get("summary") or summary

        education_requirements = [
            EducationRequirementSchema(degree=e.get("degree"), required=e.get("required", True))
            for e in education_raw if e.get("degree")
        ]

        licenses_certifications = [
            LicenseCertificationSchema(name=c["name"], required=c.get("required", True))
            for c in licenses_certs
        ]

        return JobDescriptionParseResult(
            response=JobDescriptionParseResponse(
                job_title=job_title,
                industry=industry,
                employment_type=employment_type,
                experience_required=ExperienceRequirementSchema(min_years=exp_min, max_years=exp_max),
                education=education_requirements,
                licenses_certifications=licenses_certifications,
                skills=SkillCategorySchema(technical=technical_skills, soft=soft_skills),
                responsibilities=responsibilities,
                requirements=requirements_list,
                keywords=keywords,
            ),
            company_name=company_name,
            location=location,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=salary_currency,
            summary=summary,
            required_skills=required_skills,
            preferred_skills=preferred_skills,
        )
