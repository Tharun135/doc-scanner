import re
from typing import Dict, Any

class TerminologyExtractor:
    """
    Extracts terminology-related signals from a markdown document.
    """
    def extract(self, text: str) -> Dict[str, Any]:
        text_lower = text.lower()
        
        # Inconsistent verbs (click vs tap)
        uses_click = bool(re.search(r'\bclick\b', text_lower))
        uses_tap = bool(re.search(r'\btap\b', text_lower))
        inconsistent_verbs = uses_click and uses_tap
        
        # Ambiguous pronouns
        ambiguous_pronouns = len(re.findall(r'\b(this|that|it)\b(?=\s+(?:is|was|can|will|has|should)\b)', text_lower))
        
        # Acronyms defined?
        acronyms = set(re.findall(r'\b[A-Z]{2,}\b', text))
        undefined_acronyms = 0
        for ac in acronyms:
            # Check if defined like "Term (AC)" or "AC (Term)"
            if not re.search(r'\(\s*' + re.escape(ac) + r'\s*\)', text) and not re.search(re.escape(ac) + r'\s*\([^)]+\)', text):
                undefined_acronyms += 1
                
        return {
            "inconsistent_verbs": inconsistent_verbs,
            "ambiguous_pronouns": ambiguous_pronouns,
            "undefined_acronyms": undefined_acronyms
        }
