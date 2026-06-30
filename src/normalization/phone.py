import phonenumbers
from typing import Optional
from src.utils.logger import logger

def normalize_phone(phone_str: str, default_region: str = "US") -> str:
    """Normalizes phone numbers to E.164 international format (e.g., +14155552671)."""
    if not phone_str:
        return ""
    
    # Strip basic whitespace and formatting
    cleaned = phone_str.strip()
    
    try:
        # Parse phone number
        parsed = phonenumbers.parse(cleaned, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        else:
            logger.warning(f"Phone number '{phone_str}' is parsed but is not a valid number.")
            # If invalid but parsed, format it anyway as a fallback or return original cleaned
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except Exception as e:
        logger.debug(f"Phonenumbers library failed to parse '{phone_str}': {e}. Cleaning manually.")
        
        # Manual fallback cleanup: strip non-digits except leading '+'
        has_plus = cleaned.startswith('+')
        digits = "".join(c for c in cleaned if c.isdigit())
        if has_plus:
            return f"+{digits}"
        elif len(digits) == 10:
            # Assume US default
            return f"+1{digits}"
        return digits if digits else phone_str
