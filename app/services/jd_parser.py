import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List

from app.schemas.job_description import (
    MedicalJobDescriptionResponse,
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

_CERT_ABBR_TO_FULL = {
    "ACLS": "ACLS (Advanced Cardiac Life Support)",
    "BLS": "BLS (Basic Life Support)",
    "ATLS": "ATLS (Advanced Trauma Life Support)",
    "PALS": "PALS (Pediatric Advanced Life Support)",
    "NRP": "NRP (Neonatal Resuscitation Program)",
}

_CERT_FULL_TO_ABBR = {
    "Advanced Cardiac Life Support": "ACLS",
    "Basic Life Support": "BLS",
    "Advanced Trauma Life Support": "ATLS",
    "Pediatric Advanced Life Support": "PALS",
    "Neonatal Resuscitation Program": "NRP",
}

_DEPARTMENT_KEYWORDS = [
    "ICU", "Intensive Care Unit", "Critical Care", "Emergency Department",
    "Emergency Medicine", "Trauma", "Operation Theatre", "OT",
    "Cardiology", "Neurology", "Pediatrics", "General Medicine",
    "Radiology", "Anesthesiology", "Orthopedics",
]

_WORK_MODE_KEYWORDS = {
    "On-site": ["on-site", "onsite", "on site"],
    "Remote": ["remote", "work from home", "wfh", "telecommute"],
    "Hybrid": ["hybrid"],
}

_BENEFITS_SECTION_HEADERS = [
    "benefits", "benefits & culture", "culture highlights",
    "what we offer", "perks", "compensation & benefits",
]

_NON_MEDICAL_CERTS = {"SAFe", "PMP", "PRINCE2", "Scrum Master", "ITIL", "CFA", "CPA", "FRM",
                       "Six Sigma", "Lean", "CISSP", "CISM", "CEH", "TOGAF",
                       "Google Analytics", "HubSpot"}

_EDUCATION_AND_LICENSE_TERMS = {
    "mbbs", "md physician", "ms general surgery", "indian medical registration",
    "medical registration", "valid medical license", "medical license",
    "medical council registration", "valid license", "state license",
    "dea license", "fnb", "fellowship", "board certified",
}


def _format_cert_display_name(name: str) -> str:
    upper = name.upper().strip()
    if upper in _CERT_ABBR_TO_FULL:
        return _CERT_ABBR_TO_FULL[upper]
    for full, abbr in _CERT_FULL_TO_ABBR.items():
        if full.lower() in name.lower():
            return f"{abbr} ({full})"
    return name


def _deduplicate_certs(certs: List[dict]) -> List[dict]:
    seen = set()
    result = []
    for c in certs:
        name = c["name"].strip()
        upper = name.upper()
        key = upper if upper in _CERT_ABBR_TO_FULL else name.lower()
        if key not in seen:
            seen.add(key)
            c["name"] = name
            result.append(c)
        if upper in _CERT_ABBR_TO_FULL and _CERT_ABBR_TO_FULL[upper].upper() not in seen:
            pass
    return result


def _is_medical_cert(name: str) -> bool:
    return name.upper() not in {c.upper() for c in _NON_MEDICAL_CERTS}


@dataclass
class JobDescriptionParseResult:
    response: MedicalJobDescriptionResponse
    company_name: Optional[str] = None
    location: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    summary: Optional[str] = None
    experience_min: Optional[float] = None
    experience_max: Optional[float] = None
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
                after = line.split(":", 1)[-1].strip().strip("*") if ":" in line else line
                after = re.sub(r"[\u2014\u2013\u2014\u2013].*$", "", after).strip()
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

        matched_titles = []
        for title in JOB_TITLE_KEYWORDS:
            if re.search(rf"\b{re.escape(title)}s?\b", text, re.IGNORECASE):
                matched_titles.append(title)
        if matched_titles:
            return max(matched_titles, key=len)

        text_lower = text.lower()
        if any(kw in text_lower for kw in ["intensivist", "critical care", "icu"]):
            return "Critical Care Physician"
        if any(kw in text_lower for kw in ["emergency physician", "emergency medicine"]):
            return "Emergency Physician"
        if re.search(r"\bER\b", text) or re.search(r"\bED\b", text):
            return "Emergency Physician"
        if any(kw in text_lower for kw in ["physician", "medical practitioner", "clinician", "doctor"]):
            return "Physician"
        if any(kw in text_lower for kw in ["medical officer", "healthcare provider"]):
            return "Medical Officer"

        return None

    def _extract_industry(self, job_title: Optional[str], text: str) -> Optional[str]:
        healthcare_indicators = [
            "hospital", "healthcare", "medical", "clinical", "patient",
            "icu", "emergency department", "acute care", "critical care",
            "physician", "doctor", "nurse", "surgeon", "clinic",
            "mbbs", "md", "bams", "bhms",
        ]
        text_lower = text.lower()
        if any(ind in text_lower for ind in healthcare_indicators):
            return "Healthcare"

        if job_title:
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

    def _extract_work_mode(self, text: str) -> Optional[str]:
        text_lower = text.lower()
        for mode, keywords in _WORK_MODE_KEYWORDS.items():
            if any(kw in text_lower for kw in keywords):
                return mode
        return None

    def _extract_department(self, text: str) -> Optional[str]:
        text_lower = text.lower()
        dept_matches = []
        for dept in _DEPARTMENT_KEYWORDS:
            if re.search(rf"\b{re.escape(dept)}\b", text_lower):
                dept_matches.append(dept)

        if "icu" in text_lower or "intensive care" in text_lower:
            if "emergency" in text_lower or "emergency department" in text_lower:
                return "Critical Care / Emergency Medicine"
            return "Critical Care"
        if "emergency" in text_lower or "emergency department" in text_lower:
            return "Emergency Medicine"

        if dept_matches:
            return " / ".join(dept_matches[:2])
        return None

    def _extract_location(self, text: str) -> Optional[str]:
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        for line in lines:
            line_lower = line.lower()
            if line_lower.startswith("location"):
                after = line.split(":", 1)[-1].strip() if ":" in line else line
                after = re.sub(r"[\u2014\u2013\u2014\u2013].*$", "", after).strip()
                if after and len(after) < 100:
                    return after

        gpe = self.spacy_parser.extract_locations(text)
        for line in lines:
            line_lower = line.lower()
            if any(kw in line_lower for kw in ["location", "place of work"]):
                after = line.split(":", 1)[-1].strip().strip("*") if ":" in line else line
                after = re.sub(r"[\u2014\u2013\u2014\u2013].*$", "", after).strip()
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

    def _extract_benefits(self, text: str) -> List[str]:
        lines = text.split("\n")
        in_benefits = False
        benefits = []
        section_end_keywords = ["how to apply", "apply", "contact", "about us",
                                "qualifications", "requirements", "skills", "about you",
                                "location"]

        for line in lines:
            stripped = line.strip().lower().rstrip(":")
            if any(h in stripped for h in _BENEFITS_SECTION_HEADERS):
                in_benefits = True
                parts = line.split(":", 1)
                if len(parts) > 1 and len(parts[1].strip()) > 10:
                    benefits.append(parts[1].strip())
                continue

            if in_benefits:
                if stripped.startswith(("-", "\u2022", "*")):
                    cleaned = stripped.lstrip("-\u2022* ").strip()
                    if cleaned and len(cleaned) > 5:
                        benefits.append(cleaned[0].upper() + cleaned[1:])
                elif any(h in stripped for h in section_end_keywords):
                    in_benefits = False
                elif stripped and len(stripped) > 15 and not any(h in stripped for h in section_end_keywords):
                    benefits.append(stripped)

        if not benefits:
            patterns = [
                r"(?:benefits|perks|what we offer)\s*(?::|include|:)\s*(.+?)(?:\.|\n)",
            ]
            for pattern in patterns:
                match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
                if match:
                    content = match.group(1).strip()
                    for item in re.split(r"[.,;]", content):
                        item = item.strip()
                        if item and len(item) > 10:
                            benefits.append(item[0].upper() + item[1:])

        seen = set()
        unique = []
        for b in benefits:
            bl = b.lower()
            if bl not in seen:
                seen.add(bl)
                unique.append(b)
        return unique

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
                           soft: List[str], education: List[str],
                           certs: List[dict]) -> List[str]:
        keywords = []
        if job_title:
            keywords.append(job_title)
        for s in technical + soft:
            if s not in keywords:
                keywords.append(s)
        for d in education:
            if d not in keywords:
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

    def _extract_experience_list(self, text: str) -> List[str]:
        exp_list = []
        _SECTION_BOUNDARIES = r"(?:\n\s*(?:-|\u2022|\*)\s*|\n\s*(?:Preferred|Must-Have|Benefits|Qualifications|Requirements|Education|Skills)\s*:?|\n\n|$)"
        exp_indicators = [
            rf"proven\s+clinical\s+exposure\s+to\s+([\w\s]+?){_SECTION_BOUNDARIES}",
            rf"experience\s+(?:using|in|with)\s+([\w\s]+?){_SECTION_BOUNDARIES}",
            rf"(?:hands-on\s+)?competency\s+in\s+([\w\s]+?){_SECTION_BOUNDARIES}",
            rf"exposure\s+to\s+([\w\s]+?){_SECTION_BOUNDARIES}",
        ]
        for pattern in exp_indicators:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                phrase = match.group(1).strip()
                if phrase and 5 < len(phrase) < 120:
                    cleaned = re.sub(r'\s+', ' ', phrase).strip().rstrip(".,;")
                    if cleaned not in exp_list:
                        exp_list.append(cleaned[0].upper() + cleaned[1:])
        return exp_list

    def _split_certs_required_preferred(self, certs: List[dict], text: str) -> tuple:
        required = []
        preferred = []
        seen_names = set()

        must_have_section = False
        preferred_section = False
        lines = text.split("\n")
        for line in lines:
            stripped = line.strip().lower()
            if stripped in ("must-have", "must have", "required:"):
                must_have_section = True
                preferred_section = False
            elif stripped in ("preferred:", "preferred", "nice to have", "good to have"):
                preferred_section = True
                must_have_section = False
            elif any(h in stripped for h in ["benefits", "culture", "how to apply"]):
                must_have_section = False
                preferred_section = False

        for c in certs:
            name = c["name"].strip()
            display = _format_cert_display_name(name)
            key = display.split(" (")[0]

            if key.upper() in seen_names or key in seen_names:
                continue
            if display.upper() in seen_names:
                continue
            seen_names.add(key.upper())
            seen_names.add(display.upper())

            is_required = c.get("required", True)
            context_is_preferred = False
            name_lower = name.lower()
            for pref_word in PREFERRED_CONTEXT_WORDS:
                if pref_word in text.lower():
                    context_pattern = rf"{re.escape(pref_word)}.{{0,150}}{re.escape(name_lower)}"
                    if re.search(context_pattern, text.lower(), re.DOTALL):
                        context_is_preferred = True
                        break

            if preferred_section or context_is_preferred or not is_required:
                if display not in preferred:
                    preferred.append(display)
            else:
                if display not in required:
                    required.append(display)

        return required, preferred

    def parse_job_description(self, text: str) -> JobDescriptionParseResult:
        logger.info("Starting JD parse with enhanced pipeline")
        normalized_text = " ".join(text.split())

        job_title = self._extract_job_title(text)
        work_mode = self._extract_work_mode(text)
        department = self._extract_department(text)
        industry = self._extract_industry(job_title, text)
        company_name = self._extract_company_name(text)
        location = self._extract_location(text)

        raw_employment_type = self._extract_employment_type(text)
        if raw_employment_type and raw_employment_type in ("On-site", "Remote", "Hybrid"):
            employment_type = "Full-Time"
            if not work_mode:
                work_mode = raw_employment_type
        else:
            employment_type = raw_employment_type or "Full-Time"

        summary = self._extract_summary(text)

        salary_min, salary_max, salary_currency = self.salary_parser.parse_salary(normalized_text)

        technical_skills, soft_skills = self.skill_extractor.extract_skills_categorized(normalized_text)

        required_skills, preferred_skills_raw = self.skill_extractor.extract_all_skills(normalized_text)

        certifications_raw = self.skill_extractor.extract_certifications(normalized_text)
        licenses_certs = self.skill_extractor.extract_licenses_certifications(normalized_text)

        licenses_certs = [c for c in licenses_certs if _is_medical_cert(c["name"])]
        licenses_certs = [c for c in licenses_certs if not any(
            term in c["name"].lower() for term in _EDUCATION_AND_LICENSE_TERMS
        )]
        licenses_certs = _deduplicate_certs(licenses_certs)

        education_raw = self.skill_extractor.extract_education(normalized_text)

        responsibilities = self.skill_extractor.extract_responsibilities(text)

        exp_min, exp_max = self.experience_extractor.extract_experience_range(normalized_text)

        requirements_list = self._extract_requirements_list(
            text, job_title, education_raw, licenses_certs, exp_min, exp_max
        )

        experience_list = self._extract_experience_list(text)

        benefits = self._extract_benefits(text)

        keywords = self._extract_keywords(
            job_title, technical_skills, soft_skills,
            [e.get("degree", "") for e in education_raw if e.get("degree")],
            licenses_certs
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

            summary = llm_result.get("summary") or summary

        education_list = sorted(set(
            e.get("degree", "") for e in education_raw if e.get("degree")
        ))

        certs_required, certs_preferred = self._split_certs_required_preferred(licenses_certs, text)

        preferred_skills = [
            s for s in preferred_skills_raw
            if s not in required_skills
            and not any(s.lower() in t.lower() or t.lower() in s.lower()
                        for t in technical_skills)
            and not any(s.lower() in c.lower() or c.lower() in s.lower()
                        for c in certs_required + certs_preferred)
        ]

        salary_dict = None
        if salary_min is not None or salary_max is not None:
            salary_dict = {}
            if salary_min is not None:
                salary_dict["min"] = salary_min
            if salary_max is not None:
                salary_dict["max"] = salary_max
            salary_dict["currency"] = salary_currency or "INR"

        department = department or self._extract_department(text)

        return JobDescriptionParseResult(
            response=MedicalJobDescriptionResponse(
                job_title=job_title,
                department=department,
                industry=industry,
                employment_type=employment_type,
                work_mode=work_mode,
                location=location,
                education=education_list,
                certifications_required=certs_required,
                certifications_preferred=certs_preferred,
                experience_required=experience_list,
                technical_skills=technical_skills,
                soft_skills=soft_skills,
                responsibilities=responsibilities,
                preferred_skills=preferred_skills,
                benefits=benefits,
                salary=salary_dict,
                keywords=keywords,
            ),
            company_name=company_name,
            location=location,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=salary_currency,
            summary=summary,
            experience_min=exp_min,
            experience_max=exp_max,
            required_skills=required_skills,
            preferred_skills=preferred_skills,
        )
