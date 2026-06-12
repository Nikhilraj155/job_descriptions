import re
from typing import Optional, Tuple
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ExperienceExtractorService:
    @staticmethod
    def extract_experience_range(text: str) -> Tuple[Optional[float], Optional[float]]:
        normalized = " ".join(text.split())

        patterns = [
            r"(?:at least|minimum of|min\.?)\s*(\d+(?:\.\d+)?)\s*(?:\+|to|\+)\s*years?",
            r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)\s*years?(?:\s*of)?\s*(?:\w+\s+)?experience",
            r"(\d+(?:\.\d+)?)\s*\+\s*years?(?:\s*of)?\s*experience",
            r"(\d+(?:\.\d+)?)\s*years?(?:\s*of)?\s*(?:\w+\s+)?experience",
            r"experience\s*(?:of|:)?\s*(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)",
            r"experience\s*(?:of|:)?\s*(?:at least|minimum of|min\.?)?\s*(\d+(?:\.\d+)?)",
        ]

        for pattern in patterns:
            match = re.search(pattern, normalized, re.IGNORECASE)
            if match:
                groups = match.groups()
                if len(groups) >= 2 and groups[1] is not None:
                    try:
                        return float(groups[0]), float(groups[1])
                    except (ValueError, TypeError):
                        pass
                elif len(groups) >= 1:
                    try:
                        min_val = float(groups[0])
                        return min_val, min_val + 2.0
                    except (ValueError, TypeError):
                        pass

        return None, None
