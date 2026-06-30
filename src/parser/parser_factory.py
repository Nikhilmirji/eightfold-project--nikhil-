from abc import ABC, abstractmethod
from typing import Dict, Type
from src.models.source_record import SourceRecord
from src.models.canonical import CanonicalRecord
from src.utils.logger import logger

class BaseParser(ABC):
    @abstractmethod
    def parse(self, source: SourceRecord) -> CanonicalRecord:
        """Parses raw source and returns a CanonicalRecord containing raw extracted values."""
        pass

class ParserFactory:
    _parsers: Dict[str, Type[BaseParser]] = {}

    @classmethod
    def register_parser(cls, name: str, parser_class: Type[BaseParser]) -> None:
        """Registers a parser class under a given string key."""
        cls._parsers[name] = parser_class
        logger.info(f"Registered parser: {name}")

    @classmethod
    def get_parser(cls, source: SourceRecord) -> BaseParser:
        """Resolves parser class from record, instantiates it, and returns the instance."""
        parser_name = source.parser_type
        if not cls._parsers:
            cls._lazy_register_defaults()

        if parser_name not in cls._parsers:
            logger.error(f"Parser '{parser_name}' is not registered.")
            raise ValueError(f"No parser registered for class name: {parser_name}")

        logger.debug(f"Instantiating parser '{parser_name}' for file {source.file_name}")
        return cls._parsers[parser_name]()

    @classmethod
    def _lazy_register_defaults(cls) -> None:
        """Register the built-in parsers (CSV, ATS, Resume)."""
        try:
            from src.parser.csv_parser import CSVParser
            cls.register_parser("CSVParser", CSVParser)
        except ImportError as e:
            logger.error(f"Could not import CSVParser: {e}")

        try:
            from src.parser.ats_parser import ATSParser
            cls.register_parser("ATSParser", ATSParser)
        except ImportError as e:
            logger.error(f"Could not import ATSParser: {e}")

        try:
            from src.parser.resume_parser import ResumeParser
            cls.register_parser("ResumeParser", ResumeParser)
        except ImportError as e:
            logger.error(f"Could not import ResumeParser: {e}")

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Optional

def parse_sources_parallel(sources: List[SourceRecord]) -> List[CanonicalRecord]:
    """Orchestrates concurrent parsing of all detected sources using ThreadPoolExecutor."""
    logger.info(f"Initiating parallel parsing for {len(sources)} sources.")
    results: List[CanonicalRecord] = []
    
    def _parse_single(source: SourceRecord) -> Optional[CanonicalRecord]:
        try:
            parser = ParserFactory.get_parser(source)
            return parser.parse(source)
        except Exception as e:
            logger.error(f"Parser failed for {source.file_name}: {e}", exc_info=True)
            return None

    # Use a thread pool with worker count capped at the number of sources
    workers = min(len(sources), 8) if sources else 1
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_to_source = {executor.submit(_parse_single, src): src for src in sources}
        for future in as_completed(future_to_source):
            src = future_to_source[future]
            try:
                record = future.result()
                if record:
                    results.append(record)
                else:
                    logger.warning(f"Parsing returned empty record for: {src.file_name}")
            except Exception as e:
                logger.error(f"Thread execution failed for {src.file_name}: {e}", exc_info=True)

    logger.info(f"Parallel parsing completed. Successfully parsed {len(results)}/{len(sources)} sources.")
    return results

