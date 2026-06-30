# Candidate Data Transformation Pipeline

A modular, extensible, and production-inspired candidate data transformation pipeline in Python. The system ingests candidate profile data from multiple heterogeneous sources (CSV, structured JSON, and PDF resumes), parses them concurrently, standardizes data structures, deduplicates profiles, merges fields, computes data confidence levels, tracks data provenance (lineage), and projects the final output onto a validated schema.

## System Pipeline Architecture

The pipeline processes files in 14 deterministic stages:

1. **Source Detection**: Automatically scans directories, inspects extensions, MIME types, and magic bytes to classify sources.
2. **Parser Factory**: Dynamically selects and instantiates the correct parser object (CSV, ATS JSON, or Resume PDF).
3. **Parallel Parsing Engine**: Concurrently parses all independent files using `ThreadPoolExecutor` to optimize speed while isolating parser exceptions.
4. **Structured Parsers**: Parses CSVs using alias-mapping dictionaries and navigates nested ATS JSON arrays using dotted key paths.
5. **Resume PDF Engine**: Extracts text from PDF resumes using `pdfplumber`, segments sections (Experience, Skills, Education) via heading vocabularies, and extracts entities using regular expressions and heuristic rules.
6. **Canonical Intermediate Model**: Standardizes all fields into a unified intermediate record format wrapping values with provenance metadata.
7. **Normalization Engine**: Standardizes telephone numbers to E.164 (`phonenumbers`), validates emails, formats ISO dates (`python-dateutil`), and maps company/skill aliases.
8. **Entity Resolution**: Computes weighted similarity scores (matching emails, phones, URLs, and name fuzzy ratios using `RapidFuzz`) and groups duplicates.
9. **Merge Engine**: Field-by-field merge rule priorities (Confidence -> Date -> Source Weight -> String Length) and aggregates matching complex lists (Experiences/Education) through fuzzy key matches.
10. **Confidence Engine**: Calculates a granular confidence score (0.0 to 1.0) based on source, extraction mode, validation, and consensus support.
11. **Provenance Engine**: Builds a complete lineage log trace indicating the origin and reasoning for every selected value.
12. **Projection Layer**: Dynamically includes, excludes, or renames attributes based on schemas requested by downstream systems.
13. **Validation Layer**: Uses Pydantic models to validate the data type, required fields, formatting rules, and structural consistency.
14. **Final Output**: Serializes the validated candidate profiles to `output/candidate.json`.

---

## Directory Structure

```
├── README.md                  # Project documentation
├── requirements.txt           # External Python dependencies
├── config.json                # Mappings, weights, section headings, and aliases config
├── run.py                     # Main pipeline entry orchestrator
├── generate_sample_inputs.py  # Utility to generate test inputs (CSV, JSON, PDF)
│
├── sample_input/              # Auto-generated source directory
│   ├── recruiter.csv
│   ├── resume.pdf
│   └── ats.json
│
├── output/                    # Pipeline outputs folder
│   └── candidate.json         # Serialized candidate profiles output
│
├── src/                       # Pipeline source package
│   ├── models/
│   │      canonical.py        # Canonical record and entry objects
│   │      source_record.py    # Source file descriptor record
│   ├── parser/
│   │      parser_factory.py   # BaseParser interface and factory loader
│   │      csv_parser.py       # Alias-mapped CSV parser
│   │      ats_parser.py       # Dotted-path JSON parser
│   │      resume_parser.py    # PDF text segmentation parser
│   │      source_detector.py  # Extension/MIME signature detector
│   ├── normalization/
│   │      normalizer.py       # Main normalization engine
│   │      phone.py            # Phone parsing utilities (E.164)
│   │      email.py            # Email validation and cleanup utilities
│   │      skills.py           # Skill alias lookup
│   │      dates.py            # Dateutil normalization
│   │      company.py          # Company & Location mappings
│   ├── entity_resolution/
│   │      matcher.py          # Weighted match clustering and resolver
│   ├── merge/
│   │      merger.py           # Priority selection and list merging rules
│   ├── confidence/
│   │      confidence_engine.py# Mathematical confidence scoring formulas
│   ├── provenance/
│   │      provenance.py       # Field lineage log generator
│   ├── projection/
│   │      projector.py        # Configurable field renaming and projection layer
│   ├── validation/
│   │      validator.py        # Pydantic schema validation layer
│   └── utils/
│          logger.py           # Pipeline logger
│          constants.py        # Pipeline constants and defaults
│
└── tests/                     # Unit test suite
       └── test_pipeline.py
```

---

## Setup & Running Guide

### 1. Prerequisites
Ensure you have Python 3.10+ installed.

### 2. Install Dependencies
```bash
python -m pip install -r requirements.txt
```

### 3. Generate Mock Inputs
We provide a helper utility script to generate sample candidate input files (including building a resume PDF):
```bash
python generate_sample_inputs.py
```

### 4. Run the Pipeline
Orchestrate parsing, merging, scoring, and validating:
```bash
python run.py
```
This generates the final candidate profile at `output/candidate.json`.

### 5. Running Tests
Run the pipeline unit test suite:
```bash
python -m pytest
```
