import json
import re
import phonenumbers
from typing import List, Dict, Any, TypeVar
from src.models.canonical import CanonicalRecord, AnnotatedValue, Location, EducationEntry, ExperienceEntry
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH

T = TypeVar('T')

class ConfidenceEngine:
    def __init__(self) -> None:
        self.source_reliability = {}
        self.extraction_reliability = {}
        self._load_config()

    def _load_config(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                self.source_reliability = config.get("source_reliability", {
                    "ats_json": 0.95,
                    "resume_pdf": 0.85,
                    "recruiter_csv": 0.80
                })
                self.extraction_reliability = config.get("extraction_reliability", {
                    "direct_json": 1.0,
                    "csv_mapping": 0.9,
                    "regex": 0.85,
                    "section_heuristic": 0.8,
                    "dictionary_match": 0.7,
                    "global_search": 0.6,
                    "heuristic": 0.5
                })
        except Exception as e:
            logger.error(f"Failed to load confidence configs: {e}")

    def _get_base_reliability(self, val: AnnotatedValue) -> float:
        """Calculates base reliability (Source x Extraction) from the first provenance record."""
        if not val.provenance:
            return 0.50
        prov = val.provenance[0]
        s_rel = self.source_reliability.get(prov.source_type, 0.70)
        e_rel = self.extraction_reliability.get(prov.extraction_method, 0.50)
        return s_rel * e_rel

    def _validate_field(self, field_type: str, value: Any) -> bool:
        """Runs validation checks for standard candidate fields."""
        if not value:
            return False
            
        if field_type == "email":
            email_regex = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
            return bool(email_regex.match(str(value)))
            
        if field_type == "phone":
            try:
                parsed = phonenumbers.parse(str(value))
                return phonenumbers.is_valid_number(parsed)
            except Exception:
                # Basic check for E.164 pattern or digits count
                digits = "".join(c for c in str(value) if c.isdigit())
                return len(digits) >= 10
                
        if field_type == "date":
            # Check ISO-8601 pattern like YYYY, YYYY-MM, YYYY-MM-DD, or "Present"
            if str(value) == "Present":
                return True
            iso_regex = re.compile(r'^\d{4}(-\d{2}){0,2}$')
            return bool(iso_regex.match(str(value)))
            
        if field_type == "location":
            if isinstance(value, Location):
                return bool(value.formatted or (value.city and value.state))
            return False
            
        if field_type in ["name", "skill", "certification"]:
            return len(str(value).strip()) >= 2
            
        return True

    def calculate_field_confidence(self, field_type: str, val: AnnotatedValue[T]) -> float:
        """Calculates final confidence score combining:
           - Base reliability (Source x Extraction)
           - Validation success bonus (+0.05)
           - Cross-source agreement bonus (+0.10 per additional unique source)
        """
        if not val:
            return 0.0

        base_rel = self._get_base_reliability(val)
        
        # 1. Validation Bonus
        val_bonus = 0.0
        if self._validate_field(field_type, val.value):
            val_bonus = 0.05
        else:
            val_bonus = -0.05 # minor penalty for failing syntactic validation

        # 2. Cross-Source Agreement Bonus
        agreement_bonus = 0.0
        if val.provenance:
            unique_sources = {p.source_file for p in val.provenance if p.source_file}
            if len(unique_sources) > 1:
                agreement_bonus = (len(unique_sources) - 1) * 0.10

        final_score = base_rel + val_bonus + agreement_bonus
        # Clamp between 0.0 and 1.0
        return max(0.0, min(1.0, round(final_score, 3)))

    def process_record(self, record: CanonicalRecord) -> CanonicalRecord:
        """Computes and updates final confidence scores for all fields in the candidate profile."""
        logger.info("Computing final field-level confidence scores.")

        # Name
        if record.name:
            record.name.confidence = self.calculate_field_confidence("name", record.name)

        # Emails
        for e in record.emails:
            e.confidence = self.calculate_field_confidence("email", e)

        # Phones
        for p in record.phones:
            p.confidence = self.calculate_field_confidence("phone", p)

        # Skills
        for s in record.skills:
            s.confidence = self.calculate_field_confidence("skill", s)

        # Location
        if record.location:
            record.location.confidence = self.calculate_field_confidence("location", record.location)

        # Certifications
        for c in record.certifications:
            c.confidence = self.calculate_field_confidence("certification", c)

        # Education entries (we can compute entry-level confidence)
        for edu_anno in record.education:
            edu = edu_anno.value
            if edu:
                # Calculate confidence based on school, degree and dates completeness
                score = self._get_base_reliability(edu_anno)
                # Validation bonus if school/degree exists
                if edu.school and edu.degree:
                    score += 0.05
                # Agreement bonus
                if edu_anno.provenance:
                    unique_sources = {p.source_file for p in edu_anno.provenance if p.source_file}
                    if len(unique_sources) > 1:
                        score += (len(unique_sources) - 1) * 0.10
                edu_anno.confidence = max(0.0, min(1.0, round(score, 3)))

        # Experience entries
        for exp_anno in record.experience:
            exp = exp_anno.value
            if exp:
                score = self._get_base_reliability(exp_anno)
                if exp.company and exp.title:
                    score += 0.05
                if exp_anno.provenance:
                    unique_sources = {p.source_file for p in exp_anno.provenance if p.source_file}
                    if len(unique_sources) > 1:
                        score += (len(unique_sources) - 1) * 0.10
                exp_anno.confidence = max(0.0, min(1.0, round(score, 3)))

        logger.info("Confidence calculations completed.")
        return record
