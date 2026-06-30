import re
from typing import Optional
from src.utils.logger import logger

# Simple RFC 5322 compatible email regex
EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')

def normalize_email(email_str: str) -> str:
    """Cleans, trims, lowercases, and validates email syntax."""
    if not email_str:
        return ""
    
    cleaned = email_str.strip().lower()
    
    # Strip prefixes like "email:", "mail to:", etc.
    cleaned = re.sub(r'^(email|mail|contact|address|to)\s*:\s*', '', cleaned)
    cleaned = cleaned.strip()

    if not EMAIL_REGEX.match(cleaned):
        logger.warning(f"Email '{email_str}' did not match standard syntactic formatting.")
        
    return cleaned
