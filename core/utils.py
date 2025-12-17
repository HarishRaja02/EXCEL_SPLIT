
import os
import re
import pandas as pd
def clean_employee_name(name):
    """Clean and normalize employee names"""
    if pd.isna(name):
        return ""
    name_str = str(name).strip()
    # Remove extra spaces, special characters, convert to title case
    name_str = re.sub(r'\s+', ' ', name_str)  # Remove extra spaces
    name_str = name_str.title()  # Convert to title case
    return name_str


def extract_employee_id(text):
    """Extract employee ID from text"""
    if pd.isna(text):
        return ""
    
    text_str = str(text).strip().upper()
    
    # Common ID patterns
    patterns = [
        r'INT\d+',  # INT followed by numbers
        r'EMP\d+',  # EMP followed by numbers
        r'ID\d+',   # ID followed by numbers
        r'\b\d{5,}\b',  # 5+ digit numbers
        r'[A-Z]{2,}\d+',  # 2+ letters followed by numbers
        r'\b[A-Z]+\d+[A-Z]*\b'  # Letters, numbers, optional letters
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text_str)
        if match:
            return match.group(0)
    
    return ""

def get_department_from_filename(filename):
    """
    Extract department name from filename for Enterprise Logic.
    IMPROVED: Preserves hyphens and handles spacing cleanly.
    Example: 'SDS - Devops.xls' -> 'SDS - Devops' (instead of 'SDS  Devops')
    """
    # Remove extension
    base = os.path.splitext(filename)[0]
    
    # Replace underscores with spaces
    base = base.replace('_', ' ')
    
    # Clean up multiple spaces
    base = re.sub(r'\s+', ' ', base).strip()
    
    return base