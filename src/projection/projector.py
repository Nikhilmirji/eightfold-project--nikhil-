import json
from typing import Dict, Any, List
from src.models.canonical import CanonicalRecord, AnnotatedValue
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH

class Projector:
    def __init__(self) -> None:
        self.fields: List[str] = []
        self.rename_map: Dict[str, str] = {}
        self._load_config()

    def _load_config(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                proj = config.get("projection", {})
                self.fields = proj.get("fields", [
                    "name", "emails", "phones", "skills", "education", "experience", "location", "certifications"
                ])
                self.rename_map = proj.get("rename", {})
        except Exception as e:
            logger.error(f"Failed to load projection configuration: {e}")

    def _project_field(self, field_name: str, val: Any) -> Any:
        """Projects a single field or a list of field values, applying include/exclude filters."""
        include_prov = "provenance" in self.fields
        include_conf = "confidence" in self.fields

        def process_anno(anno: AnnotatedValue) -> Dict[str, Any]:
            res = {}
            
            # Format value (handle Location/Education/Experience objects)
            raw_val = anno.value
            if hasattr(raw_val, 'to_dict'):
                val_data = raw_val.to_dict()
            elif isinstance(raw_val, list):
                val_data = [x.to_dict() if hasattr(x, 'to_dict') else x for x in raw_val]
            else:
                val_data = raw_val
                
            res["value"] = val_data
            
            if include_conf:
                res["confidence"] = anno.confidence
            if include_prov:
                res["provenance"] = [p.to_dict() for p in anno.provenance]
                
            return res

        if isinstance(val, list):
            return [process_anno(item) for item in val if item]
        elif isinstance(val, AnnotatedValue):
            return process_anno(val)
        return val

    def project(self, record: CanonicalRecord) -> Dict[str, Any]:
        """Converts the internal Canonical Candidate Profile into the projected dictionary."""
        logger.info("Projecting candidate profile to config schema.")
        projected = {}

        # Canonical properties mapping
        prop_mapping = {
            "name": record.name,
            "emails": record.emails,
            "phones": record.phones,
            "skills": record.skills,
            "education": record.education,
            "experience": record.experience,
            "location": record.location,
            "certifications": record.certifications
        }

        for key, raw_val in prop_mapping.items():
            # Check if this base field is requested in output config
            if key in self.fields:
                projected_name = self.rename_map.get(key, key)
                projected[projected_name] = self._project_field(key, raw_val)

        # Include provenance audit log at the record level if specified
        if "provenance" in self.fields and "provenance_trail" in record.metadata:
            projected["provenance_trail"] = record.metadata["provenance_trail"]
            
        # Include candidate metadata if requested
        if "metadata" in self.fields:
            projected["metadata"] = record.metadata

        logger.info("Projection completed successfully.")
        return projected
