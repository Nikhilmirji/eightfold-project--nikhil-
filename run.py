import os
import json
import argparse
from typing import List, Dict, Any

from src.utils.logger import logger
from src.utils.constants import DEFAULT_INPUT_DIR, DEFAULT_OUTPUT_DIR, DEFAULT_OUTPUT_FILE
from src.parser.source_detector import SourceDetector
from src.parser.parser_factory import parse_sources_parallel
from src.normalization.normalizer import NormalizationEngine
from src.entity_resolution.matcher import EntityResolver
from src.merge.merger import MergeEngine
from src.confidence.confidence_engine import ConfidenceEngine
from src.provenance.provenance import ProvenanceEngine
from src.projection.projector import Projector
from src.validation.validator import ValidationLayer

def run_pipeline(input_dir: str, output_file: str) -> None:
    logger.info("=" * 60)
    logger.info("Initializing Candidate Data Transformation Pipeline")
    logger.info(f"Input Directory: {input_dir}")
    logger.info(f"Output File: {output_file}")
    logger.info("=" * 60)

    # 1. Source Detection
    detector = SourceDetector()
    sources = detector.detect_directory(input_dir)
    if not sources:
        logger.error(f"No source files detected in input directory: {input_dir}")
        return

    # 2. & 3. Parallel Parsing
    raw_records = parse_sources_parallel(sources)
    if not raw_records:
        logger.error("No records were successfully parsed.")
        return

    # 4. Normalization Engine
    normalizer = NormalizationEngine()
    normalized_records = [normalizer.normalize(rec) for rec in raw_records]

    # 5. Entity Resolution
    resolver = EntityResolver()
    groups = resolver.resolve_groups(normalized_records)

    # 6. Merging
    merger = MergeEngine()
    merged_profiles = [merger.merge_records(group) for group in groups]

    # 7. Confidence Engine
    confidence_engine = ConfidenceEngine()
    scored_profiles = [confidence_engine.process_record(p) for p in merged_profiles]

    # 8. Provenance Engine
    provenance_engine = ProvenanceEngine()
    traceable_profiles = [provenance_engine.generate_provenance_report(p) for p in scored_profiles]

    # 9. Projection Layer
    projector = Projector()
    projected_outputs = [projector.project(p) for p in traceable_profiles]

    # 10. Validation Layer
    validator = ValidationLayer()
    valid_count = 0
    final_candidates = []

    for idx, projected in enumerate(projected_outputs):
        success, errors = validator.validate_projected_json(projected)
        
        name_obj = projected.get("name")
        candidate_name = None
        if name_obj and isinstance(name_obj, dict):
            candidate_name = name_obj.get("value")
        if not candidate_name:
            candidate_name = f"Candidate_{idx}"
            
        if success:
            valid_count += 1
            logger.info(f"Candidate '{candidate_name}' passed schema validation.")
        else:
            logger.warning(
                f"Candidate '{candidate_name}' failed validation with {len(errors)} error(s). "
                "Processing will continue."
            )
        # We append all candidates to output, but flag or log them.
        final_candidates.append(projected)

    # Save output
    try:
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        # If there is exactly one candidate, save as a single object, otherwise as a list
        output_data = final_candidates[0] if len(final_candidates) == 1 else final_candidates
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
            
        # Print final JSON directly to terminal for demo visibility
        print("\n" + "=" * 15 + " FINAL GENERATED CANDIDATE JSON DATA " + "=" * 15)
        print(json.dumps(output_data, indent=2, ensure_ascii=False))
        print("=" * 67 + "\n")
            
        logger.info("=" * 60)
        logger.info(f"Pipeline executed successfully. Output written to: {output_file}")
        logger.info(f"Processed: {len(sources)} sources | Candidates resolved: {len(final_candidates)} | Validated: {valid_count}")
        logger.info("=" * 60)
    except Exception as e:
        logger.error(f"Failed to write output candidate profiles to file: {e}", exc_info=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Candidate Data Transformation Pipeline")
    parser.add_argument("--input", default=DEFAULT_INPUT_DIR, help="Path to sample input directory")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_FILE, help="Path to save candidates JSON output")
    args = parser.parse_args()

    run_pipeline(args.input, args.output)
