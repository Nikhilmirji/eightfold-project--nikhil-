from typing import Dict, Any, List
from src.models.canonical import CanonicalRecord, AnnotatedValue
from src.utils.logger import logger

class ProvenanceEngine:
    def __init__(self) -> None:
        pass

    def _format_field_lineage(self, field_name: str, val: Any) -> Dict[str, Any]:
        """Formats the provenance audit trail for a single field or element."""
        if not val or not isinstance(val, AnnotatedValue):
            return {
                "selected_value": None,
                "history": [],
                "confidence": 0.0
            }
            
        history = []
        for prov in val.provenance:
            history.append({
                "source_file": prov.source_file,
                "source_type": prov.source_type,
                "original_field": prov.original_field,
                "original_value": str(prov.original_value),
                "extraction_method": prov.extraction_method,
                "timestamp": prov.timestamp,
                "selection_rule": prov.rule_applied,
                "selection_reason": prov.reason
            })
            
        # Format complex structures neatly
        val_display = val.value
        if hasattr(val_display, 'to_dict'):
            val_display = val_display.to_dict()
        elif isinstance(val_display, list):
            val_display = [x.to_dict() if hasattr(x, 'to_dict') else x for x in val_display]

        return {
            "selected_value": val_display,
            "confidence_score": val.confidence,
            "extraction_method": val.extraction_method,
            "lineage": history
        }

    def generate_provenance_report(self, record: CanonicalRecord) -> CanonicalRecord:
        """Constructs an end-to-end traceability report and saves it in the record's metadata."""
        logger.info("Generating provenance traceability report.")
        
        report: Dict[str, Any] = {}
        
        # Single value fields
        report["name"] = self._format_field_lineage("name", record.name)
        report["location"] = self._format_field_lineage("location", record.location)
        
        # Multi-value list fields
        report["emails"] = [self._format_field_lineage(f"emails[{i}]", e) for i, e in enumerate(record.emails)]
        report["phones"] = [self._format_field_lineage(f"phones[{i}]", p) for i, p in enumerate(record.phones)]
        report["skills"] = [self._format_field_lineage(f"skills[{i}]", s) for i, s in enumerate(record.skills)]
        report["certifications"] = [self._format_field_lineage(f"certifications[{i}]", c) for i, c in enumerate(record.certifications)]
        
        # Complex records list fields
        report["education"] = [self._format_field_lineage(f"education[{i}]", edu) for i, edu in enumerate(record.education)]
        report["experience"] = [self._format_field_lineage(f"experience[{i}]", exp) for i, exp in enumerate(record.experience)]

        # Attach report to record metadata
        record.metadata["provenance_trail"] = report
        
        logger.info("Provenance report attached to candidate metadata.")
        return record
