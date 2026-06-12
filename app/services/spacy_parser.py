import spacy
import re
from typing import Dict, List, Tuple, Optional
from app.utils.logger import get_logger

logger = get_logger(__name__)


class SpacyParserService:
    _nlp = None

    def __init__(self):
        if SpacyParserService._nlp is None:
            logger.info("Loading spaCy model 'en_core_web_sm'...")
            try:
                SpacyParserService._nlp = spacy.load("en_core_web_sm")
                logger.info("spaCy model loaded successfully.")
            except Exception as e:
                logger.error(f"Failed to load spaCy model 'en_core_web_sm': {str(e)}")
                raise RuntimeError("spaCy model 'en_core_web_sm' is not installed or available.")

    def parse_text(self, text: str):
        return SpacyParserService._nlp(text)

    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        doc = self.parse_text(text)
        entities = {"ORG": [], "GPE": [], "PERSON": [], "MONEY": [], "DATE": [], "PRODUCT": []}
        for ent in doc.ents:
            if ent.label_ in entities:
                cleaned = ent.text.strip().replace("\n", " ")
                if cleaned and cleaned not in entities[ent.label_]:
                    entities[ent.label_].append(cleaned)
        return entities

    def extract_organizations(self, text: str) -> List[str]:
        entities = self.extract_entities(text)
        return entities.get("ORG", [])

    def extract_locations(self, text: str) -> List[str]:
        entities = self.extract_entities(text)
        return entities.get("GPE", [])

    def extract_job_title(self, text: str) -> Optional[str]:
        from app.constants.job_constants import JOB_TITLE_KEYWORDS
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        for line in lines[:15]:
            for title in JOB_TITLE_KEYWORDS:
                if re.search(rf"\b{re.escape(title)}\b", line, re.IGNORECASE):
                    if len(line) < 100:
                        return line.strip().rstrip(".")

        doc = self.parse_text(text[:2000])
        for ent in doc.ents:
            if ent.label_ == "ORG":
                continue
        return None

    def extract_company_name(self, text: str) -> Optional[str]:
        entities = self.extract_organizations(text)
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        for line in lines[:10]:
            line_lower = line.lower()
            if any(kw in line_lower for kw in ["company", "about us", "about the company", "organization"]):
                return line.split(":", 1)[-1].strip() if ":" in line else line

        if entities:
            org_name = max(entities, key=len)
            if len(org_name) >= 3:
                return org_name

        return None

    def extract_skills_spacy(self, text: str) -> List[str]:
        doc = self.parse_text(text)
        skills = []
        for ent in doc.ents:
            if ent.label_ == "PRODUCT":
                skills.append(ent.text.strip())
        return skills
