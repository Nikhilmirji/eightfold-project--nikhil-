import os

# Base Directories
WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG_PATH = os.path.join(WORKSPACE_DIR, "config.json")
DEFAULT_INPUT_DIR = os.path.join(WORKSPACE_DIR, "tests")
DEFAULT_OUTPUT_DIR = os.path.join(WORKSPACE_DIR, "output")
DEFAULT_OUTPUT_FILE = os.path.join(DEFAULT_OUTPUT_DIR, "candidate.json")

# Extraction Methods
METHOD_DIRECT_JSON = "direct_json"
METHOD_CSV_MAPPING = "csv_mapping"
METHOD_REGEX = "regex"
METHOD_SECTION_HEURISTIC = "section_heuristic"
METHOD_DICTIONARY_MATCH = "dictionary_match"
METHOD_GLOBAL_SEARCH = "global_search"
METHOD_HEURISTIC = "heuristic"

# Source Types
SOURCE_ATS_JSON = "ats_json"
SOURCE_RECRUITER_CSV = "recruiter_csv"
SOURCE_RESUME_PDF = "resume_pdf"
