import re
from typing import Dict, Any

class TranslationExtractor:
    """
    Extracts translation-related signals from a markdown document.
    """
    def extract(self, text: str) -> Dict[str, Any]:
        words = len(re.findall(r'\b\w+\b', text))
        acronyms = len(set(re.findall(r'\b[A-Z]{2,}\b', text)))
        
        # Look for UI terms that are NOT quoted
        # Heuristic: Title Case words near interaction verbs not inside quotes or backticks
        unquoted_ui = 0
        button_pattern = r'\b(click|press|select|tap|choose)\s+([A-Z][A-Za-z ]{0,20})\b'
        for match in re.finditer(button_pattern, text):
            start = match.start()
            surrounding = text[max(0, start-1):match.end()+1]
            if '"' not in surrounding and "'" not in surrounding and '`' not in surrounding:
                unquoted_ui += 1
                
        # Conditionals
        conditionals = len(re.findall(r'\b(if|when|depending on|unless)\b', text, re.IGNORECASE))
        
        return {
            "word_count": words,
            "acronym_count": acronyms,
            "unquoted_ui_elements": unquoted_ui,
            "conditional_sentences": conditionals
        }
