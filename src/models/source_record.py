from dataclasses import dataclass
from typing import Optional

@dataclass
class SourceRecord:
    file_path: str
    file_name: str
    mime_type: str
    file_signature: str
    source_type: str  # e.g., 'ats_json', 'recruiter_csv', 'resume_pdf'
    parser_type: str  # e.g., 'ATSParser', 'CSVParser', 'ResumeParser'
    parsing_strategy: str  # 'structured' or 'unstructured'
    detected_at: str  # ISO timestamp
