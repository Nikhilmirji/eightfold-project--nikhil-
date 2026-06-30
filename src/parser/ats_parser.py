import json
import datetime
from typing import List, Dict, Any, Optional
from src.parser.parser_factory import BaseParser
from src.models.source_record import SourceRecord
from src.models.canonical import CanonicalRecord, AnnotatedValue, ProvenanceRecord, Location, EducationEntry, ExperienceEntry
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH, METHOD_DIRECT_JSON

class ATSParser(BaseParser):
    def __init__(self) -> None:
        self.mappings = {}
        self._load_mappings()

    def _load_mappings(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                self.mappings = config.get("ats_mapping", {})
        except Exception as e:
            logger.error(f"Failed to load ATS JSON mappings: {e}")

    def _resolve_path(self, data: Any, path: str) -> Any:
        """Helper to traverse nested dicts using dotted notation (e.g. 'candidate.personal_info.name')."""
        if not path:
            return None
        parts = path.split(".")
        current = data
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif isinstance(current, list):
                # Try to parse index
                try:
                    idx = int(part)
                    current = current[idx]
                except (ValueError, IndexError):
                    return None
            else:
                return None
        return current

    def parse(self, source: SourceRecord) -> CanonicalRecord:
        logger.info(f"Starting parsing of ATS JSON file: {source.file_name}")
        record = CanonicalRecord()
        
        try:
            with open(source.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            record.raw_values = data
            timestamp = datetime.datetime.now().isoformat()

            # Helper to wrap value in AnnotatedValue with provenance
            def create_annotated(val: Any, field_name: str) -> AnnotatedValue:
                return AnnotatedValue(
                    value=val,
                    confidence=0.0,
                    extraction_method=METHOD_DIRECT_JSON,
                    provenance=[ProvenanceRecord(
                        source_file=source.file_name,
                        source_type=source.source_type,
                        original_field=field_name,
                        original_value=val,
                        extraction_method=METHOD_DIRECT_JSON,
                        timestamp=timestamp
                    )]
                )

            # Name
            name_path = self.mappings.get("name")
            name_val = self._resolve_path(data, name_path)
            if name_val and isinstance(name_val, str):
                record.name = create_annotated(name_val.strip(), name_path)

            # Emails
            email_path = self.mappings.get("emails")
            email_val = self._resolve_path(data, email_path)
            if email_val:
                emails = email_val if isinstance(email_val, list) else [email_val]
                for email in emails:
                    if email and isinstance(email, str):
                        record.emails.append(create_annotated(email.strip(), email_path))

            # Phones
            phone_path = self.mappings.get("phones")
            phone_val = self._resolve_path(data, phone_path)
            if phone_val:
                phones = phone_val if isinstance(phone_val, list) else [phone_val]
                for phone in phones:
                    if phone and isinstance(phone, str):
                        record.phones.append(create_annotated(phone.strip(), phone_path))

            # Skills
            skills_path = self.mappings.get("skills")
            skills_val = self._resolve_path(data, skills_path)
            if skills_val:
                skills = skills_val if isinstance(skills_val, list) else [skills_val]
                for skill in skills:
                    if skill and isinstance(skill, str):
                        record.skills.append(create_annotated(skill.strip(), skills_path))

            # Location
            loc_path = self.mappings.get("location")
            loc_val = self._resolve_path(data, loc_path)
            if loc_val:
                loc_obj = Location()
                if isinstance(loc_val, dict):
                    loc_obj.city = loc_val.get("city")
                    loc_obj.state = loc_val.get("state")
                    loc_obj.country = loc_val.get("country")
                    loc_obj.postal_code = loc_val.get("postal_code")
                    loc_obj.formatted = loc_val.get("formatted") or ", ".join(
                        filter(None, [loc_obj.city, loc_obj.state, loc_obj.country])
                    )
                elif isinstance(loc_val, str):
                    loc_obj.formatted = loc_val.strip()
                    # Try to separate city, state
                    if "," in loc_val:
                        parts = [p.strip() for p in loc_val.split(",")]
                        if len(parts) >= 1: loc_obj.city = parts[0]
                        if len(parts) >= 2: loc_obj.state = parts[1]
                        if len(parts) >= 3: loc_obj.country = parts[2]
                record.location = create_annotated(loc_obj, loc_path)

            # Certifications
            cert_path = self.mappings.get("certifications")
            cert_val = self._resolve_path(data, cert_path)
            if cert_val:
                certs = cert_val if isinstance(cert_val, list) else [cert_val]
                for cert in certs:
                    if cert and isinstance(cert, str):
                        record.certifications.append(create_annotated(cert.strip(), cert_path))

            # Education
            edu_path = self.mappings.get("education")
            edu_val = self._resolve_path(data, edu_path)
            if edu_val and isinstance(edu_val, list):
                for item in edu_val:
                    if isinstance(item, dict):
                        edu_entry = EducationEntry(
                            degree=item.get("degree"),
                            school=item.get("school") or item.get("institution"),
                            major=item.get("major") or item.get("field_of_study") or item.get("branch"),
                            start_date=item.get("start_date"),
                            end_date=item.get("end_date") or (str(item.get("graduationYear")) if item.get("graduationYear") else None)
                        )
                        record.education.append(create_annotated(edu_entry, edu_path))

            # Experience
            exp_path = self.mappings.get("experience")
            exp_val = self._resolve_path(data, exp_path)
            if exp_val and isinstance(exp_val, list):
                for item in exp_val:
                    if isinstance(item, dict):
                        exp_entry = ExperienceEntry(
                            title=item.get("title") or item.get("role") or item.get("designation"),
                            company=item.get("company") or item.get("employer"),
                            location=item.get("location"),
                            start_date=item.get("start_date") or item.get("startDate"),
                            end_date=item.get("end_date") or item.get("endDate"),
                            description=item.get("description")
                        )
                        record.experience.append(create_annotated(exp_entry, exp_path))

            logger.info(f"Successfully parsed ATS JSON file: {source.file_name}")

        except Exception as e:
            logger.error(f"Error parsing ATS JSON file {source.file_name}: {e}", exc_info=True)

        return record
