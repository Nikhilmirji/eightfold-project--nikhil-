import os
import mimetypes
import datetime
from typing import List, Dict, Any, Optional, Callable
from src.models.source_record import SourceRecord
from src.utils.logger import logger
from src.utils.constants import SOURCE_ATS_JSON, SOURCE_RECRUITER_CSV, SOURCE_RESUME_PDF

# Signature checking helpers
def check_pdf_signature(header: bytes) -> bool:
    return header.startswith(b'%PDF')

def check_json_signature(header: bytes) -> bool:
    stripped = header.strip()
    return stripped.startswith(b'{') or stripped.startswith(b'[')

def check_csv_signature(header: bytes) -> bool:
    # CSV is plain text, check if text-like and contains commas or standard delimiters
    try:
        text = header.decode('utf-8', errors='ignore')
        # Simple check for CSV characteristics
        return any(c in text for c in [',', ';', '\t'])
    except Exception:
        return False

class SourceDetector:
    def __init__(self) -> None:
        # Registry of source type detectors
        # Each registry entry: (source_type, parser_type, parsing_strategy, extensions_list, mime_types_list, signature_check_fn)
        self.registry: List[Dict[str, Any]] = []
        
        # Register default handlers
        self.register_source(
            source_type=SOURCE_ATS_JSON,
            parser_type="ATSParser",
            parsing_strategy="structured",
            extensions=[".json"],
            mime_types=["application/json", "text/json"],
            signature_check=check_json_signature
        )
        self.register_source(
            source_type=SOURCE_RECRUITER_CSV,
            parser_type="CSVParser",
            parsing_strategy="structured",
            extensions=[".csv"],
            mime_types=["text/csv", "application/csv"],
            signature_check=check_csv_signature
        )
        self.register_source(
            source_type=SOURCE_RESUME_PDF,
            parser_type="ResumeParser",
            parsing_strategy="unstructured",
            extensions=[".pdf"],
            mime_types=["application/pdf"],
            signature_check=check_pdf_signature
        )

    def register_source(
        self,
        source_type: str,
        parser_type: str,
        parsing_strategy: str,
        extensions: List[str],
        mime_types: List[str],
        signature_check: Optional[Callable[[bytes], bool]] = None
    ) -> None:
        """Allows registering a new source type dynamically."""
        # Normalize extensions to lowercase
        exts = [e.lower() for e in extensions]
        self.registry.append({
            "source_type": source_type,
            "parser_type": parser_type,
            "parsing_strategy": parsing_strategy,
            "extensions": exts,
            "mime_types": mime_types,
            "signature_check": signature_check
        })
        logger.info(f"Registered new source type: {source_type} (Parser: {parser_type})")

    def detect_file(self, file_path: str) -> Optional[SourceRecord]:
        """Detect the source type and metadata of a single file."""
        if not os.path.isfile(file_path):
            logger.warning(f"File path does not exist: {file_path}")
            return None

        file_name = os.path.basename(file_path)
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()

        # Ignore code, log, and markdown files
        if ext in [".py", ".pyc", ".log", ".md"]:
            return None

        # Guess MIME type
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "application/octet-stream"

        # Read first 1024 bytes for file signature check
        header_bytes = b""
        try:
            with open(file_path, "rb") as f:
                header_bytes = f.read(1024)
        except Exception as e:
            logger.error(f"Error reading signature for {file_name}: {e}")

        # Check registry rules
        best_match = None
        for entry in self.registry:
            score = 0
            
            # Match signature (highest priority)
            if entry["signature_check"] and entry["signature_check"](header_bytes):
                score += 10
            
            # Match extension
            if ext in entry["extensions"]:
                score += 5
                
            # Match mime type
            if mime_type in entry["mime_types"]:
                score += 3
                
            if score >= 5: # Needs at least signature or extension match
                if not best_match or score > best_match["score"]:
                    best_match = {
                        "entry": entry,
                        "score": score
                    }

        if best_match:
            entry = best_match["entry"]
            detected_at = datetime.datetime.now().isoformat()
            
            # Try to decode or summarize signature for audit log
            sig_summary = header_bytes[:10].hex()
            
            record = SourceRecord(
                file_path=os.path.abspath(file_path),
                file_name=file_name,
                mime_type=mime_type,
                file_signature=sig_summary,
                source_type=entry["source_type"],
                parser_type=entry["parser_type"],
                parsing_strategy=entry["parsing_strategy"],
                detected_at=detected_at
            )
            logger.info(f"Detected file: {file_name} as {record.source_type} (Parser: {record.parser_type})")
            return record

        logger.warning(f"Could not classify file: {file_name}")
        return None

    def detect_directory(self, directory_path: str) -> List[SourceRecord]:
        """Scan directory and return SourceRecords for all matching files."""
        records = []
        if not os.path.isdir(directory_path):
            logger.error(f"Directory path does not exist: {directory_path}")
            return records

        for item in os.listdir(directory_path):
            full_path = os.path.join(directory_path, item)
            if os.path.isfile(full_path):
                record = self.detect_file(full_path)
                if record:
                    records.append(record)
        return records
