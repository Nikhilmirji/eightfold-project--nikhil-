import json
from typing import Dict, Optional
from src.models.canonical import Location
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH

class CompanyLocationNormalizer:
    def __init__(self) -> None:
        self.companies_aliases: Dict[str, str] = {}
        self.locations_aliases: Dict[str, str] = {}
        self._load_aliases()

    def _load_aliases(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                norm = config.get("normalization", {})
                
                # Normalize keys to lowercase for robust lookup
                self.companies_aliases = {k.strip().lower(): v for k, v in norm.get("companies_aliases", {}).items()}
                self.locations_aliases = {k.strip().lower(): v for k, v in norm.get("locations_aliases", {}).items()}
        except Exception as e:
            logger.error(f"Failed to load company/location aliases in normalizer: {e}")

    def normalize_company(self, company_str: str) -> str:
        """Normalizes company names via lookup dictionary and formatting cleanup."""
        if not company_str:
            return ""
        
        # Remove trailing corporate designations for basic cleanup (e.g. Inc, LLC, Corp)
        cleaned = company_str.strip()
        cleaned_lower = cleaned.lower()
        
        # Strip common punctuation
        cleaned_clean = cleaned_lower.replace(",", "").replace(".", "").replace(";", "")
        
        # Check direct lookup first
        if cleaned_lower in self.companies_aliases:
            return self.companies_aliases[cleaned_lower]
        if cleaned_clean in self.companies_aliases:
            return self.companies_aliases[cleaned_clean]
            
        # Fallback to cleaning trailing corporate suffixes
        cleaned_suffixes = cleaned
        suffixes = [" inc", " llc", " corp", " corporation", " ltd", " co", " incorporated"]
        for suffix in suffixes:
            if cleaned_lower.endswith(suffix):
                cleaned_suffixes = cleaned[:-len(suffix)].strip()
                break
                
        # Clean any trailing punctuation from suffix removal
        cleaned_suffixes = cleaned_suffixes.rstrip(",. ")
        return cleaned_suffixes if cleaned_suffixes else cleaned

    def normalize_location(self, loc: Location) -> Location:
        """Normalizes a Location object fields and resolves format aliases."""
        if not loc:
            return Location()

        # Normalize individual fields
        if loc.city: loc.city = loc.city.strip().title()
        if loc.state: loc.state = loc.state.strip().upper()
        if loc.country: loc.country = loc.country.strip().title()
        if loc.postal_code: loc.postal_code = loc.postal_code.strip()
        
        if loc.formatted:
            fmt_lower = loc.formatted.strip().lower()
            if fmt_lower in self.locations_aliases:
                loc.formatted = self.locations_aliases[fmt_lower]
                # Re-parse formatted to update city/state if needed
                parts = [p.strip() for p in loc.formatted.split(",")]
                if len(parts) >= 1: loc.city = parts[0].title()
                if len(parts) >= 2: loc.state = parts[1].upper()
                if len(parts) >= 3: loc.country = parts[2].title()
            else:
                loc.formatted = loc.formatted.strip()
        else:
            # Build formatted from fields
            parts = [p for p in [loc.city, loc.state, loc.country] if p]
            loc.formatted = ", ".join(parts)
            
        return loc
