import re
from dateutil import parser
from src.utils.logger import logger

def normalize_date(date_str: str) -> str:
    """Converts a raw date string into ISO-8601 format (YYYY-MM-DD or YYYY-MM).
       Returns 'Present' if matching current work markers.
    """
    if not date_str:
        return ""
    
    cleaned = date_str.strip()
    cleaned_lower = cleaned.lower()
    
    # Handle current role endpoints
    if cleaned_lower in ["present", "current", "now", "ongoing"]:
        return "Present"
        
    # Remove ordinal suffix formatting, e.g. "May 1st 2021" -> "May 1 2021"
    cleaned = re.sub(r'\b(\d+)(st|nd|rd|th)\b', r'\1', cleaned)
    
    try:
        # Parse date
        parsed_dt = parser.parse(cleaned, fuzzy=True)
        
        # Check if original string contains days. If it's only Month Year, output YYYY-MM
        # E.g. "May 2021" doesn't have specific days, so we output "2021-05"
        # We check by looking for number of digits or standard patterns
        # A simple check: if date string contains only 1 number (the year) and letters (the month)
        # e.g., "June 2018", or if it is just "2018"
        has_day = False
        
        # Look for numbers that represent days (1 to 31) when not the year
        numbers = re.findall(r'\b\d{1,4}\b', date_str)
        if len(numbers) >= 2:
            # Check if any number is a 1-2 digit number representing a day
            # Usually date contains day, month, year. If we have year (4 digits) and another number (1-2 digits),
            # that other number could be month or day. If it is month, is there a day?
            # Let's count tokens. E.g., if there's a day, parsed string has day.
            # A safe way is to check if we can match any standard date format or just output YYYY-MM-DD
            # Let's check if the date string has a day. E.g., "05/2018" has 2 numbers, "05/12/2018" has 3.
            # If 3 numbers, or contains month and day.
            # Let's look for month names and a 1-2 digit number that's not the year.
            month_names = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
            has_month_word = any(m in cleaned_lower for m in month_names)
            
            if has_month_word:
                # If it has a month word and at least one 1-2 digit number:
                # e.g. "May 15, 2020" -> numbers will contain ['15', '2020']. "May 2020" -> ['2020']
                other_numbers = [n for n in numbers if len(n) <= 2]
                if other_numbers:
                    has_day = True
            else:
                # E.g., "12/05/2018" -> 3 numbers. "05/2018" -> 2 numbers.
                if len(numbers) >= 3:
                    has_day = True

        if has_day:
            return parsed_dt.strftime("%Y-%m-%d")
        else:
            # Just year-month
            # Check if only year was provided
            if re.match(r'^\d{4}$', cleaned):
                return parsed_dt.strftime("%Y")
            return parsed_dt.strftime("%Y-%m")
            
    except Exception as e:
        logger.debug(f"Failed to parse date '{date_str}' using dateutil: {e}. Returning original.")
        return cleaned
