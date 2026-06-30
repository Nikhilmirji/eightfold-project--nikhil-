import re
from pydantic import BaseModel, Field, field_validator, ValidationError
from typing import List, Dict, Any, Optional
from src.utils.logger import logger

# Base model for value-wrapper fields
class FieldValidationBase(BaseModel):
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    provenance: Optional[List[Dict[str, Any]]] = None

# Individual fields validation
class NameValidation(FieldValidationBase):
    value: str = Field(..., min_length=2)

class EmailValidation(FieldValidationBase):
    value: str

    @field_validator("value")
    @classmethod
    def check_email_syntax(cls, v: str) -> str:
        email_regex = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
        if not email_regex.match(v):
            raise ValueError(f"Invalid email syntax format: '{v}'")
        return v

class PhoneValidation(FieldValidationBase):
    value: str

    @field_validator("value")
    @classmethod
    def check_phone_format(cls, v: str) -> str:
        # Check E.164 format: starts with +, followed by 7 to 15 digits
        if not v.startswith("+"):
            raise ValueError(f"Phone number must start with '+' for E.164: '{v}'")
        digits = "".join(c for c in v[1:] if c.isdigit())
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError(f"Phone number digit count must be between 7 and 15: '{v}'")
        return v

class SkillValidation(FieldValidationBase):
    value: str = Field(..., min_length=1)

class CertificationValidation(FieldValidationBase):
    value: str = Field(..., min_length=1)

# Nested Structures Validation
class LocationDetail(BaseModel):
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    formatted: Optional[str] = None

class LocationValidation(FieldValidationBase):
    value: LocationDetail

class EducationEntryDetail(BaseModel):
    degree: Optional[str] = None
    school: Optional[str] = None
    major: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None

    @field_validator("start_date", "end_date")
    @classmethod
    def check_date_iso(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return v
        if v in ["Present", "Current"]:
            return v
        # Standard ISO-8601 validation regex: YYYY or YYYY-MM or YYYY-MM-DD
        iso_regex = re.compile(r'^\d{4}(-\d{2}){0,2}$')
        if not iso_regex.match(v):
            raise ValueError(f"Date must be in ISO-8601 format (YYYY-MM-DD/YYYY-MM/YYYY): '{v}'")
        return v

class EducationValidation(FieldValidationBase):
    value: EducationEntryDetail

class ExperienceEntryDetail(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None

    @field_validator("start_date", "end_date")
    @classmethod
    def check_date_iso(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return v
        if v in ["Present", "Current"]:
            return v
        iso_regex = re.compile(r'^\d{4}(-\d{2}){0,2}$')
        if not iso_regex.match(v):
            raise ValueError(f"Date must be in ISO-8601 format: '{v}'")
        return v

class ExperienceValidation(FieldValidationBase):
    value: ExperienceEntryDetail

# Master Candidate validation model
class CandidateProfileValidation(BaseModel):
    name: Optional[NameValidation] = None
    email_addresses: List[EmailValidation] = Field(default_factory=list)
    phone_numbers: List[PhoneValidation] = Field(default_factory=list)
    skills: List[SkillValidation] = Field(default_factory=list)
    education: List[EducationValidation] = Field(default_factory=list)
    experience: List[ExperienceValidation] = Field(default_factory=list)
    current_location: Optional[LocationValidation] = None
    certifications: List[CertificationValidation] = Field(default_factory=list)
    provenance_trail: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class ValidationLayer:
    def __init__(self) -> None:
        pass

    def validate_projected_json(self, projected_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validates the projected JSON dictionary structure using Pydantic.
           Returns a (success_boolean, list_of_errors).
        """
        logger.info("Executing Pydantic schema validation.")
        
        # We need to map the keys dynamically or validate using a dynamic mapping
        # Since we use default rename map in projection config:
        # emails -> email_addresses, phones -> phone_numbers, location -> current_location
        # Let's align keys before passing to model to handle any customizable renaming
        aligned_data = projected_data.copy()
        
        try:
            CandidateProfileValidation(**aligned_data)
            logger.info("Pydantic validation passed successfully.")
            return True, []
        except ValidationError as e:
            errors = []
            for error in e.errors():
                loc_path = " -> ".join(str(loc) for loc in error["loc"])
                msg = f"[{loc_path}]: {error['msg']} (input: {error.get('input')})"
                errors.append(msg)
                
            logger.warning(f"Pydantic validation failed with {len(errors)} error(s):")
            for err in errors:
                logger.warning(f"  - {err}")
                
            return False, errors
