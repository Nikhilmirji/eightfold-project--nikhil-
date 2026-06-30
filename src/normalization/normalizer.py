from src.models.canonical import CanonicalRecord, AnnotatedValue, Location
from src.normalization.phone import normalize_phone
from src.normalization.email import normalize_email
from src.normalization.skills import SkillsNormalizer
from src.normalization.dates import normalize_date
from src.normalization.company import CompanyLocationNormalizer
from src.utils.logger import logger

class NormalizationEngine:
    def __init__(self) -> None:
        self.skills_normalizer = SkillsNormalizer()
        self.company_location_normalizer = CompanyLocationNormalizer()

    def normalize(self, record: CanonicalRecord) -> CanonicalRecord:
        """Transforms raw extracted values into standardized canonical representations."""
        logger.info("Starting candidate record normalization.")
        
        # Name
        if record.name and record.name.value:
            # Clean spaces, title case
            raw_name = record.name.value.strip()
            # Title case but preserve capitalization in abbreviations like 'III', 'Jr.'
            normalized_name = " ".join(part.title() if len(part) > 2 and not part.isupper() else part for part in raw_name.split())
            record.name.value = normalized_name

        # Emails
        for email_anno in record.emails:
            if email_anno.value:
                email_anno.value = normalize_email(email_anno.value)

        # Phones
        for phone_anno in record.phones:
            if phone_anno.value:
                phone_anno.value = normalize_phone(phone_anno.value)

        # Skills
        for skill_anno in record.skills:
            if skill_anno.value:
                skill_anno.value = self.skills_normalizer.normalize(skill_anno.value)

        # Location
        if record.location and record.location.value:
            record.location.value = self.company_location_normalizer.normalize_location(record.location.value)

        # Certifications
        for cert_anno in record.certifications:
            if cert_anno.value:
                # Clean spaces, title case
                cert_anno.value = " ".join(part.title() for part in cert_anno.value.strip().split())

        # Education
        for edu_anno in record.education:
            edu = edu_anno.value
            if edu:
                if edu.school:
                    # Normalize school names using company normalization rules
                    edu.school = self.company_location_normalizer.normalize_company(edu.school)
                if edu.degree:
                    edu.degree = edu.degree.strip()
                if edu.major:
                    edu.major = edu.major.strip().title()
                if edu.start_date:
                    edu.start_date = normalize_date(edu.start_date)
                if edu.end_date:
                    edu.end_date = normalize_date(edu.end_date)

        # Experience
        for exp_anno in record.experience:
            exp = exp_anno.value
            if exp:
                if exp.company:
                    exp.company = self.company_location_normalizer.normalize_company(exp.company)
                if exp.title:
                    exp.title = exp.title.strip().title()
                if exp.location:
                    # Create dummy location and normalize it
                    dummy_loc = Location(formatted=exp.location)
                    normalized_loc = self.company_location_normalizer.normalize_location(dummy_loc)
                    exp.location = normalized_loc.formatted
                if exp.start_date:
                    exp.start_date = normalize_date(exp.start_date)
                if exp.end_date:
                    exp.end_date = normalize_date(exp.end_date)
                if exp.description:
                    # Remove excess whitespace/newlines
                    exp.description = " ".join(exp.description.strip().split())

        logger.info("Normalization completed.")
        return record
