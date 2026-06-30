import os
import pytest
from src.models.source_record import SourceRecord
from src.models.canonical import CanonicalRecord, AnnotatedValue, ProvenanceRecord, Location, EducationEntry, ExperienceEntry
from src.parser.source_detector import SourceDetector
from src.parser.parser_factory import ParserFactory
from src.normalization.phone import normalize_phone
from src.normalization.email import normalize_email
from src.normalization.dates import normalize_date
from src.normalization.skills import SkillsNormalizer
from src.normalization.company import CompanyLocationNormalizer
from src.entity_resolution.matcher import EntityResolver
from src.merge.merger import MergeEngine
from src.confidence.confidence_engine import ConfidenceEngine
from src.validation.validator import ValidationLayer

# --- Test Source Detection ---
def test_source_detector():
    detector = SourceDetector()
    
    # We test detection rules with mock contents
    # Creating a temp file with PDF signature
    temp_pdf = "temp_test_resume.pdf"
    with open(temp_pdf, "wb") as f:
        f.write(b"%PDF-1.4\n%mock content")
        
    try:
        record = detector.detect_file(temp_pdf)
        assert record is not None
        assert record.source_type == "resume_pdf"
        assert record.parser_type == "ResumeParser"
        assert record.parsing_strategy == "unstructured"
    finally:
        if os.path.exists(temp_pdf):
            os.remove(temp_pdf)

# --- Test Parser Factory ---
def test_parser_factory():
    record = SourceRecord(
        file_path="mock.json",
        file_name="mock.json",
        mime_type="application/json",
        file_signature="",
        source_type="ats_json",
        parser_type="ATSParser",
        parsing_strategy="structured",
        detected_at="2026-06-30T00:00:00"
    )
    parser = ParserFactory.get_parser(record)
    assert parser.__class__.__name__ == "ATSParser"

# --- Test Normalizations ---
def test_phone_normalization():
    assert normalize_phone("+1 (415) 555-2671") == "+14155552671"
    assert normalize_phone("415 555 2671") == "+14155552671"
    assert normalize_phone("invalid phone") == "invalid phone"

def test_email_normalization():
    assert normalize_email("  John.Doe@Gmail.com  ") == "john.doe@gmail.com"
    assert normalize_email("Email: jdoe@company.com") == "jdoe@company.com"

def test_date_normalization():
    assert normalize_date("May 2021") == "2021-05"
    assert normalize_date("2020-05-15") == "2020-05-15"
    assert normalize_date("Present") == "Present"

def test_skills_normalization():
    normalizer = SkillsNormalizer()
    assert normalizer.normalize("nodejs") == "Node.js"
    assert normalizer.normalize("JS") == "JavaScript"
    assert normalizer.normalize("UnknownSkill") == "UnknownSkill"

def test_company_normalization():
    normalizer = CompanyLocationNormalizer()
    assert normalizer.normalize_company("Google Inc.") == "Google"
    assert normalizer.normalize_company("Google LLC") == "Google"
    assert normalizer.normalize_company("Microsoft Corporation") == "Microsoft"

# --- Test Entity Resolution ---
def test_entity_resolver():
    resolver = EntityResolver()
    
    # Matching records
    rec1 = CanonicalRecord(
        name=AnnotatedValue("John Doe"),
        emails=[AnnotatedValue("john@example.com")]
    )
    rec2 = CanonicalRecord(
        name=AnnotatedValue("Johnathan Doe"),
        emails=[AnnotatedValue("john@example.com")]
    )
    
    score, explanation = resolver.calculate_similarity(rec1, rec2)
    assert score >= resolver.threshold
    assert explanation["decision"] == "MATCH"

# --- Test Merge Engine ---
def test_merge_engine():
    merger = MergeEngine()
    
    val1 = AnnotatedValue(
        value="John Doe",
        provenance=[ProvenanceRecord(
            source_file="file1.csv", source_type="recruiter_csv",
            original_field="Name", original_value="John Doe",
            extraction_method="csv_mapping", timestamp="2026-06-30T10:00:00"
        )]
    )
    val2 = AnnotatedValue(
        value="Johnathan Doe",
        provenance=[ProvenanceRecord(
            source_file="file2.json", source_type="ats_json",
            original_field="full_name", original_value="Johnathan Doe",
            extraction_method="direct_json", timestamp="2026-06-30T11:00:00"
        )]
    )
    
    # Priority rules: ats_json has reliability 0.95 vs recruiter_csv 0.80
    best = merger._select_best_value([val1, val2])
    assert best.value == "Johnathan Doe"

# --- Test Confidence Engine ---
def test_confidence_engine():
    engine = ConfidenceEngine()
    
    val = AnnotatedValue(
        value="john@example.com",
        provenance=[
            ProvenanceRecord(
                source_file="ats.json", source_type="ats_json",
                original_field="email", original_value="john@example.com",
                extraction_method="direct_json", timestamp="2026-06-30T10:00:00"
            ),
            # Consensus source
            ProvenanceRecord(
                source_file="resume.pdf", source_type="resume_pdf",
                original_field="email", original_value="john@example.com",
                extraction_method="regex", timestamp="2026-06-30T10:00:00"
            )
        ]
    )
    
    # Base = 0.95 * 1.0 = 0.95. Validated Email = +0.05. Agreement = +0.10. Total = 1.0 (capped).
    conf = engine.calculate_field_confidence("email", val)
    assert conf == 1.0

# --- Test Validation Layer ---
def test_validation_layer():
    validator = ValidationLayer()
    
    projected = {
        "name": {"value": "John Doe", "confidence": 0.95},
        "email_addresses": [{"value": "john.doe@gmail.com", "confidence": 1.0}],
        "phone_numbers": [{"value": "+14155552671", "confidence": 1.0}]
    }
    
    success, errors = validator.validate_projected_json(projected)
    assert success is True
    assert len(errors) == 0

    # Invalid email
    invalid_projected = {
        "name": {"value": "John Doe", "confidence": 0.95},
        "email_addresses": [{"value": "invalid_email_no_at", "confidence": 1.0}]
    }
    success, errors = validator.validate_projected_json(invalid_projected)
    assert success is False
    assert len(errors) > 0
