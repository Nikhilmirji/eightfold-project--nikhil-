import re
import json
import datetime
import pdfplumber
from typing import List, Dict, Any, Optional, Tuple
from src.parser.parser_factory import BaseParser
from src.models.source_record import SourceRecord
from src.models.canonical import CanonicalRecord, AnnotatedValue, ProvenanceRecord, Location, EducationEntry, ExperienceEntry
from src.utils.logger import logger
from src.utils.constants import (
    CONFIG_PATH,
    METHOD_REGEX,
    METHOD_SECTION_HEURISTIC,
    METHOD_DICTIONARY_MATCH,
    METHOD_GLOBAL_SEARCH
)

class ResumeParser(BaseParser):
    def __init__(self) -> None:
        self.headings = {}
        self.skills_list = []
        self._load_config()

    def _load_config(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                rp_config = config.get("resume_parser", {})
                self.headings = rp_config.get("headings", {})
                self.skills_list = rp_config.get("skills_list", [])
        except Exception as e:
            logger.error(f"Failed to load resume parser configurations: {e}")

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        # Remove weird character encodings
        text = text.replace('\xa0', ' ').replace('\u200b', '')
        # Replace multiple spaces
        text = re.sub(r'[ \t]+', ' ', text)
        return text

    def _extract_sections(self, lines: List[str]) -> Dict[str, List[str]]:
        """Segments text lines into sections based on heading keywords."""
        sections = {"header": []}
        current_section = "header"
        
        # Flatten headings config to mapping: lowercase heading -> canonical section name
        heading_map = {}
        for section_name, keywords in self.headings.items():
            for kw in keywords:
                heading_map[kw.lower()] = section_name

        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                continue
            
            # Check if line looks like a header (short, capitalized, matches keyword)
            is_header = False
            line_clean = re.sub(r'[:\-\d\(\)]', '', line_stripped).strip().lower()
            
            if len(line_stripped) < 40:
                # Check direct match
                if line_clean in heading_map:
                    current_section = heading_map[line_clean]
                    is_header = True
                else:
                    # Check token-based matching for headers (e.g. "Work Experience" or "Academic History")
                    for kw, sec in heading_map.items():
                        if kw in line_clean and (len(line_clean) - len(kw)) < 5:
                            current_section = sec
                            is_header = True
                            break

            if is_header:
                if current_section not in sections:
                    sections[current_section] = []
                # Don't add the section title line to the section content
                continue

            sections[current_section].append(line_stripped)

        return sections

    def parse(self, source: SourceRecord) -> CanonicalRecord:
        logger.info(f"Starting parsing of Resume PDF file: {source.file_name}")
        record = CanonicalRecord()
        timestamp = datetime.datetime.now().isoformat()

        raw_text = ""
        try:
            with pdfplumber.open(source.file_path) as pdf:
                pages_text = []
                for i, page in enumerate(pdf.pages):
                    page_text = page.extract_text()
                    if page_text:
                        pages_text.append(page_text)
                raw_text = "\n".join(pages_text)
        except Exception as e:
            logger.error(f"Failed to extract PDF text from {source.file_name}: {e}", exc_info=True)
            return record

        cleaned_text = self._clean_text(raw_text)
        record.raw_values["extracted_text"] = cleaned_text
        
        lines = [line.strip() for line in cleaned_text.split('\n') if line.strip()]
        if not lines:
            logger.warning(f"No text extracted from PDF {source.file_name}")
            return record

        # Segment sections
        sections = self._extract_sections(lines)
        
        # Name heuristic: typically the first non-empty line of the header, if it is not an email/phone/url
        name_candidate = None
        for line in sections.get("header", [])[:3]:
            # Regex patterns to exclude contact info
            if "@" in line or "linkedin.com" in line or "github.com" in line:
                continue
            if re.search(r'\d{3,}', line): # skip lines with long numbers (phones, zip codes)
                continue
            if len(line) < 3 or len(line) > 50:
                continue
            name_candidate = line
            break
            
        if not name_candidate and lines:
            # Fallback to absolute first line
            name_candidate = lines[0]
            
        if name_candidate:
            record.name = AnnotatedValue(
                value=name_candidate,
                confidence=0.0,
                extraction_method=METHOD_SECTION_HEURISTIC,
                provenance=[ProvenanceRecord(
                    source_file=source.file_name,
                    source_type=source.source_type,
                    original_field="Header Section First Line",
                    original_value=name_candidate,
                    extraction_method=METHOD_SECTION_HEURISTIC,
                    timestamp=timestamp
                )]
            )

        # Regex definitions
        email_regex = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
        phone_regex = r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        linkedin_regex = r'(?:https?://)?(?:www\.)?linkedin\.com/in/[a-zA-Z0-9_-]+/?'
        github_regex = r'(?:https?://)?(?:www\.)?github\.com/[a-zA-Z0-9_-]+/?'

        # Helper for regex extraction
        def extract_all_regex(pattern: str, text: str) -> List[str]:
            return list(set(re.findall(pattern, text)))

        # 1. Email Extraction
        emails = extract_all_regex(email_regex, cleaned_text)
        for email in emails:
            record.emails.append(AnnotatedValue(
                value=email,
                confidence=0.0,
                extraction_method=METHOD_REGEX,
                provenance=[ProvenanceRecord(
                    source_file=source.file_name,
                    source_type=source.source_type,
                    original_field="raw_text",
                    original_value=email,
                    extraction_method=METHOD_REGEX,
                    timestamp=timestamp
                )]
            ))

        # 2. Phone Extraction
        phones = extract_all_regex(phone_regex, cleaned_text)
        for phone in phones:
            record.phones.append(AnnotatedValue(
                value=phone,
                confidence=0.0,
                extraction_method=METHOD_REGEX,
                provenance=[ProvenanceRecord(
                    source_file=source.file_name,
                    source_type=source.source_type,
                    original_field="raw_text",
                    original_value=phone,
                    extraction_method=METHOD_REGEX,
                    timestamp=timestamp
                )]
            ))

        # 3. Links (LinkedIn, GitHub) in metadata
        linkedin_urls = extract_all_regex(linkedin_regex, cleaned_text)
        if linkedin_urls:
            record.metadata["linkedin_url"] = linkedin_urls[0]
        github_urls = extract_all_regex(github_regex, cleaned_text)
        if github_urls:
            record.metadata["github_url"] = github_urls[0]

        # 4. Skills extraction via dictionary match
        skills_found = set()
        text_lower = cleaned_text.lower()
        for skill in self.skills_list:
            # Word boundary matching to avoid substring match issues, e.g. "go" matching inside "google"
            pattern = r'\b' + re.escape(skill.lower()) + r'\b'
            # Also handle skills with dots/dashes like C++, Node.js
            if '++' in skill or '.' in skill or '#' in skill:
                pattern = re.escape(skill.lower())
            
            if re.search(pattern, text_lower):
                skills_found.add(skill)

        # Also search in the dedicated skills section with higher weight/preference
        skills_sec_text = " ".join(sections.get("skills", [])).lower()
        for skill in self.skills_list:
            pattern = r'\b' + re.escape(skill.lower()) + r'\b'
            if '++' in skill or '.' in skill or '#' in skill:
                pattern = re.escape(skill.lower())
            
            if re.search(pattern, skills_sec_text):
                skills_found.add(skill)

        for skill in skills_found:
            record.skills.append(AnnotatedValue(
                value=skill,
                confidence=0.0,
                extraction_method=METHOD_DICTIONARY_MATCH,
                provenance=[ProvenanceRecord(
                    source_file=source.file_name,
                    source_type=source.source_type,
                    original_field="skills_dictionary",
                    original_value=skill,
                    extraction_method=METHOD_DICTIONARY_MATCH,
                    timestamp=timestamp
                )]
            ))

        # 5. Experience Section Parsing (Heuristic + Date recognition)
        # Search patterns for dates: e.g. "Jan 2018 - Dec 2020", "2019 - Present"
        date_range_regex = r'((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{2}/\d{4}|\b\d{4}\b)\s*[-–to]+\s*((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{2}/\d{4}|\b\d{4}\b|Present|Current)'
        
        exp_lines = sections.get("experience", [])
        if not exp_lines and not sections.get("header"):
            # If no sections, scan global text
            exp_lines = lines
            
        current_exp: Optional[ExperienceEntry] = None
        current_desc: List[str] = []
        exp_prov_field = "experience_section" if "experience" in sections else "global_text"

        for line in exp_lines:
            # Check if line contains a date range (indicates start of a job role)
            match = re.search(date_range_regex, line, re.IGNORECASE)
            if match:
                # Save previous job role if it exists
                if current_exp:
                    current_exp.description = " ".join(current_desc).strip()
                    record.experience.append(AnnotatedValue(
                        value=current_exp,
                        confidence=0.0,
                        extraction_method=METHOD_SECTION_HEURISTIC,
                        provenance=[ProvenanceRecord(
                            source_file=source.file_name,
                            source_type=source.source_type,
                            original_field=exp_prov_field,
                            original_value=current_exp.title or "Job Entry",
                            extraction_method=METHOD_SECTION_HEURISTIC,
                            timestamp=timestamp
                        )]
                    ))
                    current_desc = []
                
                start_dt, end_dt = match.group(1), match.group(2)
                # Parse title/company from the line
                # e.g., "Software Engineer at Google, Jan 2018 - Present"
                # Strip date range from line to help extract title/company
                line_no_date = line.replace(match.group(0), "").strip()
                # Clean up punctuation around date range
                line_no_date = re.sub(r'[\(\),;\-\–\s]+$', '', line_no_date)
                line_no_date = re.sub(r'^[\(\),;\-\–\s]+', '', line_no_date)

                # Heuristic split for title and company (e.g. looking for "at", "@", or commas)
                title, company = None, None
                if " at " in line_no_date:
                    parts = line_no_date.split(" at ", 1)
                    title = parts[0].strip()
                    company = parts[1].strip()
                elif " @ " in line_no_date:
                    parts = line_no_date.split(" @ ", 1)
                    title = parts[0].strip()
                    company = parts[1].strip()
                elif "," in line_no_date:
                    parts = line_no_date.split(",", 1)
                    title = parts[0].strip()
                    company = parts[1].strip()
                else:
                    title = line_no_date
                    company = None

                current_exp = ExperienceEntry(
                    title=title,
                    company=company,
                    start_date=start_dt.strip(),
                    end_date=end_dt.strip()
                )
            else:
                if current_exp:
                    current_desc.append(line)
                elif len(exp_lines) < 20: # If section is very short and no date range, just append lines as description
                    current_desc.append(line)

        # Save last job
        if current_exp:
            current_exp.description = " ".join(current_desc).strip()
            record.experience.append(AnnotatedValue(
                value=current_exp,
                confidence=0.0,
                extraction_method=METHOD_SECTION_HEURISTIC,
                provenance=[ProvenanceRecord(
                    source_file=source.file_name,
                    source_type=source.source_type,
                    original_field=exp_prov_field,
                    original_value=current_exp.title or "Job Entry",
                    extraction_method=METHOD_SECTION_HEURISTIC,
                    timestamp=timestamp
                )]
            ))

        # 6. Education Section Parsing
        edu_lines = sections.get("education", [])
        current_edu: Optional[EducationEntry] = None
        edu_prov_field = "education_section" if "education" in sections else "global_text"

        degree_keywords = [
            r'B\.S\.?', r'M\.S\.?', r'B\.A\.?', r'M\.A\.?', r'Ph\.D\.?', r'Bachelor', r'Master', r'Doctor',
            r'B\.Tech', r'M\.Tech', r'B\.E\.?', r'M\.E\.?', r'Degree', r'Diploma', r'BBA', r'MBA'
        ]
        degree_regex = r'\b(' + '|'.join(degree_keywords) + r')\b'

        for line in edu_lines:
            # Check for school keyword or degree keyword
            has_degree = re.search(degree_regex, line, re.IGNORECASE)
            has_school = any(kw in line.lower() for kw in ["university", "college", "school", "institute", "academy"])
            
            # Simple Date Check in line (e.g. "Graduated 2020" or "2016-2020")
            year_match = re.findall(r'\b\d{4}\b', line)
            
            if has_degree or has_school:
                if current_edu:
                    record.education.append(AnnotatedValue(
                        value=current_edu,
                        confidence=0.0,
                        extraction_method=METHOD_SECTION_HEURISTIC,
                        provenance=[ProvenanceRecord(
                            source_file=source.file_name,
                            source_type=source.source_type,
                            original_field=edu_prov_field,
                            original_value=current_edu.degree or current_edu.school or "Education Entry",
                            extraction_method=METHOD_SECTION_HEURISTIC,
                            timestamp=timestamp
                        )]
                    ))
                
                # Heuristically set values
                degree = None
                school = None
                major = None
                
                # If both school and degree are on the same line, split them
                if has_school and has_degree:
                    # Very simple heuristic: search for comma or "from"
                    if " from " in line.lower():
                        parts = re.split(r'\s+from\s+', line, flags=re.IGNORECASE)
                        degree = parts[0].strip()
                        school = parts[1].strip()
                    elif "," in line:
                        parts = line.split(",", 1)
                        degree = parts[0].strip()
                        school = parts[1].strip()
                    else:
                        school = line
                elif has_school:
                    school = line
                else:
                    degree = line

                # Try to extract major (e.g. "in Computer Science")
                major_match = re.search(r'\bin\s+([a-zA-Z\s]+)', line, re.IGNORECASE)
                if major_match:
                    major = major_match.group(1).strip()
                    # Clean up trailing date strings or formatting
                    major = re.sub(r'[\(\),\d]+.*$', '', major).strip()

                start_date = year_match[0] if len(year_match) >= 1 else None
                end_date = year_match[1] if len(year_match) >= 2 else (year_match[0] if len(year_match) == 1 else None)

                current_edu = EducationEntry(
                    degree=degree,
                    school=school,
                    major=major,
                    start_date=start_date,
                    end_date=end_date
                )
            elif current_edu:
                # Add text to school or major if empty
                if not current_edu.school and has_school:
                    current_edu.school = line
                elif not current_edu.degree and has_degree:
                    current_edu.degree = line
                elif not current_edu.major and any(kw in line.lower() for kw in ["science", "engineering", "business", "arts", "major"]):
                    current_edu.major = line

        # Save last education entry
        if current_edu:
            record.education.append(AnnotatedValue(
                value=current_edu,
                confidence=0.0,
                extraction_method=METHOD_SECTION_HEURISTIC,
                provenance=[ProvenanceRecord(
                    source_file=source.file_name,
                    source_type=source.source_type,
                    original_field=edu_prov_field,
                    original_value=current_edu.degree or current_edu.school or "Education Entry",
                    extraction_method=METHOD_SECTION_HEURISTIC,
                    timestamp=timestamp
                )]
            ))

        # 7. Global fallback for Location: look for zip code or City, ST pattern in header or global text
        loc_match = re.search(r'\b([a-zA-Z\s]{3,20}),\s*([a-zA-Z]{2})\b', cleaned_text)
        if loc_match:
            city, state = loc_match.group(1).strip(), loc_match.group(2).strip()
            # Ensure it's not a False Positive (e.g. not matching regular text tokens like "However, we")
            if state.isupper() and len(state) == 2:
                loc_obj = Location(city=city, state=state, formatted=f"{city}, {state}")
                record.location = AnnotatedValue(
                    value=loc_obj,
                    confidence=0.0,
                    extraction_method=METHOD_GLOBAL_SEARCH,
                    provenance=[ProvenanceRecord(
                        source_file=source.file_name,
                        source_type=source.source_type,
                        original_field="raw_text",
                        original_value=loc_match.group(0),
                        extraction_method=METHOD_GLOBAL_SEARCH,
                        timestamp=timestamp
                    )]
                )

        logger.info(f"Successfully parsed Resume PDF file: {source.file_name}")
        return record
