import re
from typing import Dict, Any, List

class SignalExtractor:
    """
    Extracts measurable signals from a markdown document to form a feature vector
    for downstream risk analyzers.
    """
    def extract(self, text: str) -> Dict[str, Any]:
        signals = {
            "sentences": self._count_sentences(text),
            "words": self._count_words(text),
            "headings": self._count_headings(text),
            "steps": self._count_steps(text),
            "tables": self._count_tables(text),
            "images": self._count_images(text),
            "code_blocks": self._count_code_blocks(text),
            "warnings": self._count_admonitions(text, "warning"),
            "notes": self._count_admonitions(text, "note"),
            "cautions": self._count_admonitions(text, "caution"),
            "cross_references": self._count_links(text),
            "acronyms": self._extract_acronyms(text),
            "ui_elements": self._extract_ui_elements(text)
        }
        return signals

    def _count_words(self, text: str) -> int:
        return len(re.findall(r'\b\w+\b', text))

    def _count_sentences(self, text: str) -> int:
        # Simplistic sentence counter fallback; can be upgraded to spaCy later.
        sentences = re.split(r'[.!?]+(?:[\s\n]+|$)', text)
        return len([s for s in sentences if s.strip()])
        
    def _count_headings(self, text: str) -> int:
        return len(re.findall(r'^#{1,6}\s+.+$', text, re.MULTILINE))

    def _count_steps(self, text: str) -> int:
        # Count ordered list items
        return len(re.findall(r'^\s*\d+\.\s+.+$', text, re.MULTILINE))

    def _count_tables(self, text: str) -> int:
        # Rough heuristic for markdown tables
        lines = text.split('\n')
        table_rows = sum(1 for line in lines if re.match(r'^\s*\|.*\|\s*$', line))
        # This gives total rows, but for "number of tables" we can just look for the separator line: |---|---|
        return len(re.findall(r'\|[\s\-:]+\|[\s\-:]+\|', text, re.MULTILINE))

    def _count_images(self, text: str) -> int:
        return len(re.findall(r'!\[.*?\]\(.*?\)', text))

    def _count_code_blocks(self, text: str) -> int:
        return len(re.findall(r'^```', text, re.MULTILINE)) // 2

    def _count_admonitions(self, text: str, admonition_type: str) -> int:
        # MkDocs style admonitions
        return len(re.findall(fr'^!!! {admonition_type}', text, re.MULTILINE | re.IGNORECASE))

    def _count_links(self, text: str) -> int:
        # Find markdown links, ignoring images
        all_links_and_images = len(re.findall(r'\[.*?\]\(.*?\)', text))
        images = self._count_images(text)
        return max(0, all_links_and_images - images)

    def _extract_acronyms(self, text: str) -> List[str]:
        acronyms = set(re.findall(r'\b[A-Z]{2,}\b', text))
        return sorted(list(acronyms))

    def _extract_ui_elements(self, text: str) -> List[str]:
        # Heuristic: Title case words near "click", "select", "press"
        ui_elements = set()
        matches = re.finditer(r'\b(click|select|press|tap|choose)\s+["\']?([A-Z][A-Za-z\s]{0,20})["\']?', text, re.IGNORECASE)
        for match in matches:
            ui_elements.add(match.group(2).strip())
        return sorted(list(ui_elements))
