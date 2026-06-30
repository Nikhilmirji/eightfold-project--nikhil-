import json
import datetime
from typing import List, Dict, Any, Optional, TypeVar
from rapidfuzz import fuzz
from src.models.canonical import CanonicalRecord, AnnotatedValue, ProvenanceRecord, Location, EducationEntry, ExperienceEntry
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH

T = TypeVar('T')

class MergeEngine:
    def __init__(self) -> None:
        self.source_priorities = {}
        self.source_reliability = {}
        self.extraction_reliability = {}
        self._load_config()

    def _load_config(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                self.source_priorities = config.get("source_priorities", {})
                self.source_reliability = config.get("source_reliability", {})
                self.extraction_reliability = config.get("extraction_reliability", {})
        except Exception as e:
            logger.error(f"Failed to load merge configs: {e}")

    def _get_initial_confidence(self, val: AnnotatedValue) -> float:
        """Calculates initial confidence based on source and extraction reliability."""
        if not val.provenance:
            return 0.5
        
        prov = val.provenance[0]
        s_rel = self.source_reliability.get(prov.source_type, 0.70)
        e_rel = self.extraction_reliability.get(prov.extraction_method, 0.50)
        return s_rel * e_rel

    def _select_best_value(self, values: List[AnnotatedValue[T]]) -> AnnotatedValue[T]:
        """Selects the single best value from candidate options using priority rules:
           1. Highest Confidence
           2. Most Recent Timestamp
           3. Source Priority
           4. Longest value (as tie-breaker)
        """
        if not values:
            raise ValueError("Values list cannot be empty")
        if len(values) == 1:
            return values[0]

        best_val = values[0]
        best_conf = self._get_initial_confidence(best_val)
        
        # Helper to get timestamp
        def get_ts(v: AnnotatedValue) -> str:
            return v.provenance[0].timestamp if v.provenance else ""

        # Helper to get source priority rank (higher priority first)
        def get_priority(v: AnnotatedValue) -> int:
            if not v.provenance:
                return 0
            return self.source_priorities.get(v.provenance[0].source_type, 0)

        # Helper to get string length
        def get_len(v: AnnotatedValue) -> int:
            if not v.value:
                return 0
            if isinstance(v.value, Location):
                return len(v.value.formatted or "")
            return len(str(v.value))

        for candidate in values[1:]:
            cand_conf = self._get_initial_confidence(candidate)
            
            # Rule 1: Highest Confidence
            if cand_conf != best_conf:
                if cand_conf > best_conf:
                    best_val = candidate
                    best_conf = cand_conf
                continue

            # Rule 2: Most Recent Timestamp
            cand_ts = get_ts(candidate)
            best_ts = get_ts(best_val)
            if cand_ts != best_ts:
                if cand_ts > best_ts:
                    best_val = candidate
                    best_conf = cand_conf
                continue

            # Rule 3: Source Priority
            cand_prio = get_priority(candidate)
            best_prio = get_priority(best_val)
            if cand_prio != best_prio:
                if cand_prio > best_prio:
                    best_val = candidate
                    best_conf = cand_conf
                continue

            # Rule 4: Longest String Length (Tie-breaker)
            if get_len(candidate) > get_len(best_val):
                best_val = candidate
                best_conf = cand_conf

        # Ensure we record in provenance that this was chosen from candidates
        reasons = []
        for v in values:
            if v.provenance:
                reasons.append(f"{v.provenance[0].source_type}({v.value})")
                
        # Clone the best value and aggregate provenances if necessary
        merged = AnnotatedValue(
            value=best_val.value,
            confidence=best_conf,
            extraction_method=best_val.extraction_method,
            provenance=best_val.provenance.copy()
        )
        
        # Add selection reason to provenance
        if merged.provenance:
            merged.provenance[0].rule_applied = "Merge Selection Rules (Confidence -> Date -> Source Prio -> Len)"
            merged.provenance[0].reason = f"Selected '{best_val.value}' out of choices: {', '.join(reasons)}"

        return merged

    def _merge_lists(self, list_of_annos: List[AnnotatedValue[str]]) -> List[AnnotatedValue[str]]:
        """Merges lists of primitive string items (e.g. emails, phone numbers, skills)
           eliminating duplicates while aggregating provenance.
        """
        merged_dict: Dict[str, AnnotatedValue[str]] = {}
        for item in list_of_annos:
            if not item.value:
                continue
            key = item.value.strip().lower()
            if key in merged_dict:
                existing = merged_dict[key]
                # Accumulate provenance
                for p in item.provenance:
                    if p not in existing.provenance:
                        existing.provenance.append(p)
                # Keep highest confidence
                existing.confidence = max(existing.confidence, item.confidence)
            else:
                # Store a copy
                merged_dict[key] = AnnotatedValue(
                    value=item.value,
                    confidence=self._get_initial_confidence(item),
                    extraction_method=item.extraction_method,
                    provenance=item.provenance.copy()
                )
        return list(merged_dict.values())

    def _merge_education(self, records: List[CanonicalRecord]) -> List[AnnotatedValue[EducationEntry]]:
        """Deduplicates and merges education records using school and degree similarity."""
        all_edus: List[AnnotatedValue[EducationEntry]] = []
        for r in records:
            all_edus.extend(r.education)

        if not all_edus:
            return []

        merged_edus: List[AnnotatedValue[EducationEntry]] = []
        
        for cand_edu in all_edus:
            if not cand_edu.value:
                continue
            
            # Try to match with an existing merged education entry
            match_found = False
            for merged_edu in merged_edus:
                # Compare schools
                school_a = cand_edu.value.school or ""
                school_b = merged_edu.value.school or ""
                school_sim = fuzz.token_sort_ratio(school_a.lower(), school_b.lower())

                # Compare degrees/majors
                deg_a = (cand_edu.value.degree or "") + " " + (cand_edu.value.major or "")
                deg_b = (merged_edu.value.degree or "") + " " + (merged_edu.value.major or "")
                deg_sim = fuzz.token_sort_ratio(deg_a.lower(), deg_b.lower())

                if school_sim > 80 and (deg_sim > 70 or not deg_a or not deg_b):
                    match_found = True
                    # Merge individual fields of EducationEntry
                    # Degree
                    if cand_edu.value.degree and not merged_edu.value.degree:
                        merged_edu.value.degree = cand_edu.value.degree
                    # School
                    if len(school_a) > len(school_b):
                        merged_edu.value.school = school_a
                    # Major
                    if cand_edu.value.major and not merged_edu.value.major:
                        merged_edu.value.major = cand_edu.value.major
                    # Dates
                    if cand_edu.value.start_date and not merged_edu.value.start_date:
                        merged_edu.value.start_date = cand_edu.value.start_date
                    if cand_edu.value.end_date and not merged_edu.value.end_date:
                        merged_edu.value.end_date = cand_edu.value.end_date

                    # Merge provenances
                    for p in cand_edu.provenance:
                        if p not in merged_edu.provenance:
                            merged_edu.provenance.append(p)
                    
                    # Update confidence
                    merged_edu.confidence = max(merged_edu.confidence, self._get_initial_confidence(cand_edu))
                    break

            if not match_found:
                # Create a fresh copy
                merged_edus.append(AnnotatedValue(
                    value=EducationEntry(
                        degree=cand_edu.value.degree,
                        school=cand_edu.value.school,
                        major=cand_edu.value.major,
                        start_date=cand_edu.value.start_date,
                        end_date=cand_edu.value.end_date
                    ),
                    confidence=self._get_initial_confidence(cand_edu),
                    extraction_method=cand_edu.extraction_method,
                    provenance=cand_edu.provenance.copy()
                ))

        return merged_edus

    def _merge_experience(self, records: List[CanonicalRecord]) -> List[AnnotatedValue[ExperienceEntry]]:
        """Deduplicates and merges experience entries based on fuzzy company and title matching."""
        all_exps: List[AnnotatedValue[ExperienceEntry]] = []
        for r in records:
            all_exps.extend(r.experience)

        if not all_exps:
            return []

        merged_exps: List[AnnotatedValue[ExperienceEntry]] = []

        for cand_exp in all_exps:
            if not cand_exp.value:
                continue

            match_found = False
            for merged_exp in merged_exps:
                # Compare companies
                comp_a = cand_exp.value.company or ""
                comp_b = merged_exp.value.company or ""
                comp_sim = fuzz.token_sort_ratio(comp_a.lower(), comp_b.lower())

                # Compare titles
                title_a = cand_exp.value.title or ""
                title_b = merged_exp.value.title or ""
                title_sim = fuzz.token_sort_ratio(title_a.lower(), title_b.lower())

                if comp_sim > 80 and (title_sim > 70 or not title_a or not title_b):
                    match_found = True
                    # Merge fields
                    # Title
                    if len(title_a) > len(title_b):
                        merged_exp.value.title = title_a
                    # Company
                    if len(comp_a) > len(comp_b):
                        merged_exp.value.company = comp_a
                    # Location
                    if cand_exp.value.location and not merged_exp.value.location:
                        merged_exp.value.location = cand_exp.value.location
                    # Dates
                    if cand_exp.value.start_date and not merged_exp.value.start_date:
                        merged_exp.value.start_date = cand_exp.value.start_date
                    if cand_exp.value.end_date and not merged_exp.value.end_date:
                        merged_exp.value.end_date = cand_exp.value.end_date
                    # Description - keep the longest description
                    desc_a = cand_exp.value.description or ""
                    desc_b = merged_exp.value.description or ""
                    if len(desc_a) > len(desc_b):
                        merged_exp.value.description = desc_a

                    # Merge provenances
                    for p in cand_exp.provenance:
                        if p not in merged_exp.provenance:
                            merged_exp.provenance.append(p)
                    
                    # Update confidence
                    merged_exp.confidence = max(merged_exp.confidence, self._get_initial_confidence(cand_exp))
                    break

            if not match_found:
                merged_exps.append(AnnotatedValue(
                    value=ExperienceEntry(
                        title=cand_exp.value.title,
                        company=cand_exp.value.company,
                        location=cand_exp.value.location,
                        start_date=cand_exp.value.start_date,
                        end_date=cand_exp.value.end_date,
                        description=cand_exp.value.description
                    ),
                    confidence=self._get_initial_confidence(cand_exp),
                    extraction_method=cand_exp.extraction_method,
                    provenance=cand_exp.provenance.copy()
                ))

        return merged_exps

    def merge_records(self, group: List[CanonicalRecord]) -> CanonicalRecord:
        """Consolidates a group of Canonical Candidate records into a single unified record."""
        if not group:
            raise ValueError("Candidate group cannot be empty")
            
        logger.info(f"Merging group of {len(group)} records.")
        merged = CanonicalRecord()

        # Gather single values
        name_options = [r.name for r in group if r.name and r.name.value]
        if name_options:
            merged.name = self._select_best_value(name_options)

        location_options = [r.location for r in group if r.location and r.location.value]
        if location_options:
            merged.location = self._select_best_value(location_options)

        # Gather and merge lists of strings
        all_emails = []
        all_phones = []
        all_skills = []
        all_certs = []
        
        for r in group:
            all_emails.extend(r.emails)
            all_phones.extend(r.phones)
            all_skills.extend(r.skills)
            all_certs.extend(r.certifications)
            # Combine general metadata and raw values
            merged.metadata.update(r.metadata)
            
            # Trace all raw values in list
            if "raw_sources" not in merged.raw_values:
                merged.raw_values["raw_sources"] = []
            merged.raw_values["raw_sources"].append({
                "source_file": r.raw_values.get("source_file"),
                "raw_data": r.raw_values
            })

        merged.emails = self._merge_lists(all_emails)
        merged.phones = self._merge_lists(all_phones)
        merged.skills = self._merge_lists(all_skills)
        merged.certifications = self._merge_lists(all_certs)

        # Complex lists merging
        merged.education = self._merge_education(group)
        merged.experience = self._merge_experience(group)

        # Track overall metadata
        merged.metadata["merged_at"] = datetime.datetime.now().isoformat()
        merged.metadata["merged_sources_count"] = len(group)

        logger.info("Candidate records merge completed successfully.")
        return merged
