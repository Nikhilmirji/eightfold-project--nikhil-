import csv
import json
import datetime
from typing import List, Dict, Any, Optional
from src.parser.parser_factory import BaseParser
from src.models.source_record import SourceRecord
from src.models.canonical import CanonicalRecord, AnnotatedValue, ProvenanceRecord, Location
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH, METHOD_CSV_MAPPING

class CSVParser(BaseParser):
    def __init__(self) -> None:
        self.mappings = {}
        self._load_mappings()

    def _load_mappings(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                self.mappings = config.get("csv_mapping", {})
        except Exception as e:
            logger.error(f"Failed to load CSV mappings from config: {e}")

    def parse(self, source: SourceRecord) -> CanonicalRecord:
        logger.info(f"Starting parsing of CSV file: {source.file_name}")
        record = CanonicalRecord()
        record.raw_values["source_file"] = source.file_name
        
        try:
            with open(source.file_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                
            if not rows:
                logger.warning(f"CSV file {source.file_name} is empty.")
                return record
                
            # Process the first row (or we could support multiple, but assume one candidate per file for source-level deduplication)
            row = rows[0]
            record.raw_values.update(row)
            
            # Map headers to canonical fields case-insensitively
            header_map = {}
            for col in row.keys():
                col_clean = col.strip().lower()
                header_map[col_clean] = col

            timestamp = datetime.datetime.now().isoformat()

            # Helper to check if a column matches aliases for a canonical field
            def get_matching_val(canonical_field: str) -> Optional[tuple[str, str]]:
                aliases = self.mappings.get(canonical_field, [])
                for alias in aliases:
                    alias_clean = alias.strip().lower()
                    if alias_clean in header_map:
                        actual_col = header_map[alias_clean]
                        val = row[actual_col]
                        if val and val.strip():
                            return actual_col, val.strip()
                return None

            # Name
            name_match = get_matching_val("name")
            if name_match:
                col, val = name_match
                record.name = AnnotatedValue(
                    value=val,
                    confidence=0.0,  # Confidence engine will set this
                    extraction_method=METHOD_CSV_MAPPING,
                    provenance=[ProvenanceRecord(
                        source_file=source.file_name,
                        source_type=source.source_type,
                        original_field=col,
                        original_value=val,
                        extraction_method=METHOD_CSV_MAPPING,
                        timestamp=timestamp
                    )]
                )

            # Emails
            email_match = get_matching_val("emails")
            if email_match:
                col, val = email_match
                # Split by commas or semicolons
                emails_list = [e.strip() for e in val.replace(";", ",").split(",") if e.strip()]
                for e in emails_list:
                    record.emails.append(AnnotatedValue(
                        value=e,
                        confidence=0.0,
                        extraction_method=METHOD_CSV_MAPPING,
                        provenance=[ProvenanceRecord(
                            source_file=source.file_name,
                            source_type=source.source_type,
                            original_field=col,
                            original_value=e,
                            extraction_method=METHOD_CSV_MAPPING,
                            timestamp=timestamp
                        )]
                    ))

            # Phones
            phone_match = get_matching_val("phones")
            if phone_match:
                col, val = phone_match
                phones_list = [p.strip() for p in val.replace(";", ",").split(",") if p.strip()]
                for p in phones_list:
                    record.phones.append(AnnotatedValue(
                        value=p,
                        confidence=0.0,
                        extraction_method=METHOD_CSV_MAPPING,
                        provenance=[ProvenanceRecord(
                            source_file=source.file_name,
                            source_type=source.source_type,
                            original_field=col,
                            original_value=p,
                            extraction_method=METHOD_CSV_MAPPING,
                            timestamp=timestamp
                        )]
                    ))

            # Skills
            skills_match = get_matching_val("skills")
            if skills_match:
                col, val = skills_match
                skills_list = [s.strip() for s in val.replace(";", ",").split(",") if s.strip()]
                for s in skills_list:
                    record.skills.append(AnnotatedValue(
                        value=s,
                        confidence=0.0,
                        extraction_method=METHOD_CSV_MAPPING,
                        provenance=[ProvenanceRecord(
                            source_file=source.file_name,
                            source_type=source.source_type,
                            original_field=col,
                            original_value=s,
                            extraction_method=METHOD_CSV_MAPPING,
                            timestamp=timestamp
                        )]
                    ))

            # Location
            loc_match = get_matching_val("location")
            if loc_match:
                col, val = loc_match
                loc_obj = Location(formatted=val)
                # Try simple splitting to populate city/state if formatted as "City, State"
                if "," in val:
                    parts = [p.strip() for p in val.split(",")]
                    if len(parts) >= 2:
                        loc_obj.city = parts[0]
                        loc_obj.state = parts[1]
                        if len(parts) >= 3:
                            loc_obj.country = parts[2]
                record.location = AnnotatedValue(
                    value=loc_obj,
                    confidence=0.0,
                    extraction_method=METHOD_CSV_MAPPING,
                    provenance=[ProvenanceRecord(
                        source_file=source.file_name,
                        source_type=source.source_type,
                        original_field=col,
                        original_value=val,
                        extraction_method=METHOD_CSV_MAPPING,
                        timestamp=timestamp
                    )]
                )

            # Certifications
            cert_match = get_matching_val("certifications")
            if cert_match:
                col, val = cert_match
                certs_list = [c.strip() for c in val.replace(";", ",").split(",") if c.strip()]
                for c in certs_list:
                    record.certifications.append(AnnotatedValue(
                        value=c,
                        confidence=0.0,
                        extraction_method=METHOD_CSV_MAPPING,
                        provenance=[ProvenanceRecord(
                            source_file=source.file_name,
                            source_type=source.source_type,
                            original_field=col,
                            original_value=c,
                            extraction_method=METHOD_CSV_MAPPING,
                            timestamp=timestamp
                        )]
                    ))

            logger.info(f"Successfully parsed CSV file: {source.file_name}")
            
        except Exception as e:
            logger.error(f"Error parsing CSV file {source.file_name}: {e}", exc_info=True)
            # Re-raise or return partial record. We return empty record to prevent entire pipeline crash.
            
        return record
