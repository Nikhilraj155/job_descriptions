import re
from typing import List, Tuple
from app.constants.job_constants import (
    REQUIRED_SKILLS_KEYWORDS, PREFERRED_SKILLS_KEYWORDS, SOFT_SKILLS,
    REQUIRED_CONTEXT_WORDS, PREFERRED_CONTEXT_WORDS,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)

REQUIRED_TRIGGERS = [
    "must have", "required", "proficient in", "expertise in",
    "strong knowledge of", "solid experience", "deep understanding",
    "hands-on experience with", "experience with", "skilled in",
    "proven track record in", "demonstrated ability in",
]

PREFERRED_TRIGGERS = [
    "nice to have", "good to have", "preferred", "plus",
    "bonus points", "advantageous", "desirable", "beneficial",
    "familiarity with", "exposure to", "working knowledge of",
    "basic understanding of", "not required but",
]

_RESPONSIBILITY_HEADERS = [
    "responsibilities", "what you'll do", "key responsibilities",
    "role and responsibilities", "duties", "what you will do",
    "the role", "job description",
]

_REQUIREMENTS_HEADERS = [
    "requirements", "qualifications", "what we're looking for",
    "about you", "who you are", "ideal candidate", "you have",
]

_SECTION_ENDS = [
    "qualifications", "requirements", "skills", "education",
    "benefits", "about you", "who you are", "location",
    "job type", "experience", "salary",
]

_RESPONSIBILITY_VERBS = [
    "diagnos", "prescrib", "provid", "deliver", "manage", "develop",
    "create", "implement", "lead", "coordinate", "supervise", "monitor",
    "evaluate", "assess", "plan", "conduct", "perform", "prepare",
    "maintain", "support", "ensure", "collaborate", "communicate",
    "educate", "counsel", "administer", "order", "interpret",
    "intubate", "resuscitate", "stabilize", "ventilate",
    "extubate", "defibrillate", "cannulate", "catheterize",
    "auscultate", "palpate", "percuss", "auscult",
]

_GERUND_TO_BASE = {
    "diagnosing": "Diagnose",
    "prescribing": "Prescribe",
    "providing": "Provide",
    "offering": "Offer",
    "delivering": "Deliver",
    "treating": "Treat",
    "managing": "Manage",
    "developing": "Develop",
    "creating": "Create",
    "implementing": "Implement",
    "leading": "Lead",
    "coordinating": "Coordinate",
    "supervising": "Supervise",
    "monitoring": "Monitor",
    "evaluating": "Evaluate",
    "assessing": "Assess",
    "planning": "Plan",
    "conducting": "Conduct",
    "performing": "Perform",
    "preparing": "Prepare",
    "maintaining": "Maintain",
    "supporting": "Support",
    "ensuring": "Ensure",
    "collaborating": "Collaborate",
    "communicating": "Communicate",
    "educating": "Educate",
    "counseling": "Counsel",
    "administering": "Administer",
    "ordering": "Order",
    "interpreting": "Interpret",
    "intubating": "Intubate",
    "resuscitating": "Resuscitate",
    "stabilizing": "Stabilize",
    "ventilating": "Ventilate",
    "extubating": "Extubate",
    "defibrillating": "Defibrillate",
    "cannulating": "Cannulate",
    "catheterizing": "Catheterize",
}


class SkillExtractorService:

    @staticmethod
    def _extract_skills_from_list(text: str, skill_list: List[str]) -> List[str]:
        normalized = " ".join(text.split())
        found = []
        for skill in skill_list:
            pattern = rf"\b{re.escape(skill)}\b"
            if not skill[0].isalnum():
                pattern = rf"{re.escape(skill)}\b"
            if not skill[-1].isalnum():
                pattern = rf"\b{re.escape(skill)}"
            if re.search(pattern, normalized, re.IGNORECASE):
                if skill not in found:
                    found.append(skill)
        return found

    @staticmethod
    def _classify_skill(skill: str, text: str) -> bool:
        lower_text = text.lower()
        lower_skill = skill.lower()

        for trigger in REQUIRED_TRIGGERS:
            pattern = rf"{re.escape(trigger)}.{{0,150}}{re.escape(lower_skill)}"
            if re.search(pattern, lower_text, re.DOTALL):
                return True

        for trigger in PREFERRED_TRIGGERS:
            pattern = rf"{re.escape(trigger)}.{{0,150}}{re.escape(lower_skill)}"
            if re.search(pattern, lower_text, re.DOTALL):
                return False

        return True

    @staticmethod
    def extract_all_skills(text: str) -> Tuple[List[str], List[str]]:
        all_keywords = list(set(REQUIRED_SKILLS_KEYWORDS + PREFERRED_SKILLS_KEYWORDS))
        found_skills = SkillExtractorService._extract_skills_from_list(text, all_keywords)

        required = []
        preferred = []

        for skill in found_skills:
            is_req = SkillExtractorService._classify_skill(skill, text)
            if is_req:
                required.append(skill)
            else:
                preferred.append(skill)

        return required, preferred

    @staticmethod
    def extract_skills_categorized(text: str) -> Tuple[List[str], List[str]]:
        all_keywords = list(set(REQUIRED_SKILLS_KEYWORDS + PREFERRED_SKILLS_KEYWORDS))
        found_skills = SkillExtractorService._extract_skills_from_list(text, all_keywords)

        technical = []
        soft = []
        for skill in found_skills:
            if skill in SOFT_SKILLS:
                soft.append(skill)
            else:
                technical.append(skill)

        def _dedup(skills):
            skills.sort(key=len, reverse=True)
            deduped = []
            for s in skills:
                if not any(s.lower() in o.lower() and len(s) < len(o) for o in deduped):
                    deduped.append(s)
            return deduped

        return _dedup(technical), _dedup(soft)

    @staticmethod
    def extract_certifications(text: str) -> List[str]:
        from app.constants.job_constants import CERTIFICATION_KEYWORDS
        normalized = " ".join(text.split())
        found = []
        for cert in CERTIFICATION_KEYWORDS:
            pattern = rf"\b{re.escape(cert)}\b"
            delim_pattern = rf"\b{re.escape(cert)}\b"
            if re.search(delim_pattern, normalized, re.IGNORECASE):
                found.append(cert)
        return found

    @staticmethod
    def extract_licenses_certifications(text: str) -> List[dict]:
        certs = SkillExtractorService.extract_certifications(text)
        lower_text = text.lower()
        result = []
        CERT_PREFIX_WORDS = ["valid", "current", "active", "relevant"]

        for cert in certs:
            is_required = True

            prefix_pattern = rf"({'|'.join(CERT_PREFIX_WORDS)})\s+{re.escape(cert.lower())}"
            prefix_match = re.search(prefix_pattern, lower_text)
            full_name = f"{prefix_match.group(1).capitalize()} {cert}" if prefix_match else cert

            for pref_word in PREFERRED_CONTEXT_WORDS:
                if pref_word in lower_text:
                    context_pattern = rf"{re.escape(pref_word)}.{{0,100}}{re.escape(cert.lower())}"
                    if re.search(context_pattern, lower_text, re.DOTALL):
                        is_required = False
                        break
            result.append({"name": full_name, "required": is_required})
        return result

    @staticmethod
    def extract_education(text: str) -> List[dict]:
        from app.constants.job_constants import EDUCATION_DEGREES
        normalized = " ".join(text.split())
        lower_text = text.lower()
        results = []

        for degree in EDUCATION_DEGREES:
            pattern = rf"\b{re.escape(degree)}\b"
            if re.search(pattern, normalized, re.IGNORECASE):
                is_required = True
                for pref_word in PREFERRED_CONTEXT_WORDS:
                    if pref_word in lower_text:
                        context_pattern = rf"{re.escape(pref_word)}.{{0,100}}{re.escape(degree.lower())}"
                        if re.search(context_pattern, lower_text, re.DOTALL):
                            is_required = False
                            break

                entry = {"degree": degree, "required": is_required}
                if entry not in results:
                    results.append(entry)

        return results

    @staticmethod
    def extract_responsibilities(text: str) -> List[str]:
        lines = text.split("\n")
        in_section = False
        responsibilities = []

        for line in lines:
            stripped = line.strip().lower().rstrip(":")
            normalized_stripped = stripped.replace("&", "and")
            if any(h == stripped or h == normalized_stripped for h in _RESPONSIBILITY_HEADERS):
                in_section = True
                continue

            if in_section:
                if stripped.startswith("-") or stripped.startswith("\u2022") or stripped.startswith("*"):
                    cleaned = stripped.lstrip("-\u2022* ").strip()
                    if cleaned and len(cleaned) > 10:
                        responsibilities.append(cleaned)
                elif stripped and len(stripped) > 20 and not stripped.startswith(
                    ("qualifications", "requirements", "skills", "education", "about")
                ):
                    responsibilities.append(stripped)
                elif any(h in stripped for h in _SECTION_ENDS):
                    in_section = False

            if len(responsibilities) > 25:
                break

        if not responsibilities:
            for line in lines:
                stripped = line.strip().lower().rstrip(":")
                if any(h == stripped for h in _REQUIREMENTS_HEADERS):
                    in_section = True
                    continue
                if in_section:
                    if stripped.startswith("-") or stripped.startswith("\u2022") or stripped.startswith("*"):
                        cleaned = stripped.lstrip("-\u2022* ").strip()
                        if cleaned and len(cleaned) > 10:
                            responsibilities.append(cleaned)
                    elif stripped and len(stripped) > 15 and not any(h in stripped for h in _SECTION_ENDS):
                        if not any(kw in stripped for kw in ["location", "job type", "experience"]):
                            responsibilities.append(stripped)
                    elif any(h in stripped for h in ["skills", "location", "job type"]):
                        in_section = False

        if not responsibilities:
            responsibilities = SkillExtractorService._extract_responsibilities_from_prose(text)

        return responsibilities

    @staticmethod
    def _extract_responsibilities_from_prose(text: str) -> List[str]:
        result = []

        verb_pattern = "|".join(sorted(_GERUND_TO_BASE.keys(), key=len, reverse=True))
        base_verb_pattern = "|".join(sorted(set(v.lower() for v in _GERUND_TO_BASE.values()), key=len, reverse=True))

        patterns = [
            rf"by\s+({verb_pattern})\s+([\w\s-]+?)(?:[,;.]|\s+and\s+|\s*$)",
            rf",\s+({verb_pattern})\s+([\w\s-]+?)(?:[,;.]|\s+and\s+|\s*$)",
            rf"and\s+({verb_pattern})\s+([\w\s-]+?)(?:[,;.]|\s*$)",
            rf"to\s+({base_verb_pattern})\s+([\w\s-]+?)(?:\s+by\s+[\w\s-]+?)?(?:[,;.]|\s+and\s+|\s*$)",
            rf"responsible\s+for\s+({verb_pattern})\s+([\w\s-]+?)(?:[,;.]|\s+and\s+|\s*$)",
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                verb = match.group(1).lower()
                obj = match.group(2).strip()
                obj = re.sub(r'\s+', ' ', obj).strip().rstrip(".,;")
                if not obj or len(obj) < 3:
                    continue
                base_verb = _GERUND_TO_BASE.get(verb, verb.capitalize())
                responsibility = f"{base_verb} {obj}"
                if responsibility not in result:
                    result.append(responsibility)

        segments = re.split(r"[.,]", text)
        for seg in segments:
            seg = seg.strip().lower()
            first_word = seg.split()[0] if seg.split() else ""
            if first_word.endswith("ing") and len(seg) > 10:
                base_verb = _GERUND_TO_BASE.get(first_word)
                if base_verb:
                    rest = " ".join(seg.split()[1:])
                    if rest and len(rest) > 2:
                        responsibility = f"{base_verb} {rest}"
                        if responsibility not in result:
                            result.append(responsibility)
            else:
                for verb in _RESPONSIBILITY_VERBS:
                    if seg.startswith(verb) and len(seg) > 10:
                        base = seg[0].upper() + seg[1:]
                        if base not in result:
                            result.append(base)
                        break

        return result
