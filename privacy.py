"""Hide e-mail addresses and phone numbers before text is sent to the AI."""

import re

EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+358|0)[ -]?\d{1,3}(?:[ -]?\d{2,4}){1,3}(?!\d)")

PATTERNS = [("EMAIL", EMAIL_PATTERN), ("PHONE", PHONE_PATTERN)]

def mask(text):
    """Replace e-mails and phone numbers with placeholders such as [EMAIL_1].

    Returns the masked text and a dict that remembers the originals.
    """
    replacements = {}
    for kind, pattern in PATTERNS:
        number = 0
        for original in pattern.findall(text):
            if original in replacements.values():
                continue
            number += 1
            placeholder = f"[{kind}_{number}]"
            replacements[placeholder] = original
            text = text.replace(original, placeholder)
    return text, replacements

def restore(value, replacements):
    """Put the original e-mails and phone numbers back into the AI answer."""
    if isinstance(value, str):
        for placeholder, original in replacements.items():
            value = value.replace(placeholder, original)
        return value
    if isinstance(value, list):
        new_list = []
        for item in value:
            new_list.append(restore(item, replacements))
        return new_list
    if isinstance(value, dict):
        new_dict = {}
        for key, item in value.items():               
            new_dict[key] = restore(item, replacements)  
        return new_dict
    return value