import json
from typing import Dict
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH

class SkillsNormalizer:
    def __init__(self) -> None:
        self.aliases: Dict[str, str] = {}
        self._load_aliases()

    def _load_aliases(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                norm_config = config.get("normalization", {})
                # Normalize keys to lowercase for robust lookup
                self.aliases = {k.strip().lower(): v for k, v in norm_config.get("skills_aliases", {}).items()}
        except Exception as e:
            logger.error(f"Failed to load skills aliases in normalizer: {e}")

    def normalize(self, skill_str: str) -> str:
        """Resolves raw skill name to canonical name via alias mapping."""
        if not skill_str:
            return ""
        
        cleaned = skill_str.strip()
        cleaned_lower = cleaned.lower()
        
        # Check alias registry
        if cleaned_lower in self.aliases:
            return self.aliases[cleaned_lower]
            
        # Default capitalization/formatting (e.g., capitalize words or keep as is)
        # For unknown skills, keep raw formatting but clean spaces
        return cleaned
