from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, TypeVar, Generic

T = TypeVar('T')

@dataclass
class ProvenanceRecord:
    source_file: str
    source_type: str
    original_field: str
    original_value: Any
    extraction_method: str
    timestamp: str
    rule_applied: Optional[str] = None
    reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        val = self.original_value
        if hasattr(val, 'to_dict'):
            val = val.to_dict()
        elif isinstance(val, list):
            val = [x.to_dict() if hasattr(x, 'to_dict') else x for x in val]
        return {
            "source_file": self.source_file,
            "source_type": self.source_type,
            "original_field": self.original_field,
            "original_value": val,
            "extraction_method": self.extraction_method,
            "timestamp": self.timestamp,
            "rule_applied": self.rule_applied,
            "reason": self.reason
        }

@dataclass
class AnnotatedValue(Generic[T]):
    value: T
    confidence: float = 0.0
    provenance: List[ProvenanceRecord] = field(default_factory=list)
    extraction_method: str = "unknown"

    def to_dict(self) -> Dict[str, Any]:
        val = self.value
        if hasattr(val, 'to_dict'):
            val = val.to_dict()
        elif isinstance(val, list):
            val = [x.to_dict() if hasattr(x, 'to_dict') else x for x in val]
        return {
            "value": val,
            "confidence": self.confidence,
            "provenance": [p.to_dict() for p in self.provenance],
            "extraction_method": self.extraction_method
        }

@dataclass
class EducationEntry:
    degree: Optional[str] = None
    school: Optional[str] = None
    major: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "degree": self.degree,
            "school": self.school,
            "major": self.major,
            "start_date": self.start_date,
            "end_date": self.end_date
        }

@dataclass
class ExperienceEntry:
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "description": self.description
        }

@dataclass
class Location:
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    formatted: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "postal_code": self.postal_code,
            "formatted": self.formatted
        }

@dataclass
class CanonicalRecord:
    name: Optional[AnnotatedValue[str]] = None
    emails: List[AnnotatedValue[str]] = field(default_factory=list)
    phones: List[AnnotatedValue[str]] = field(default_factory=list)
    skills: List[AnnotatedValue[str]] = field(default_factory=list)
    education: List[AnnotatedValue[EducationEntry]] = field(default_factory=list)
    experience: List[AnnotatedValue[ExperienceEntry]] = field(default_factory=list)
    location: Optional[AnnotatedValue[Location]] = None
    certifications: List[AnnotatedValue[str]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    raw_values: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name.to_dict() if self.name else None,
            "emails": [e.to_dict() for e in self.emails],
            "phones": [p.to_dict() for p in self.phones],
            "skills": [s.to_dict() for s in self.skills],
            "education": [ed.to_dict() for ed in self.education],
            "experience": [ex.to_dict() for ex in self.experience],
            "location": self.location.to_dict() if self.location else None,
            "certifications": [c.to_dict() for c in self.certifications],
            "metadata": self.metadata,
            "raw_values": self.raw_values
        }
