import re
from typing import Dict, Any

class VisualExtractor:
    """
    Extracts visual signals from a markdown document.
    """
    def extract(self, text: str, soup=None) -> Dict[str, Any]:
        images = 0
        if soup:
            images = len(soup.find_all('img'))
        if images == 0:
            images = len(re.findall(r'!\[.*?\]\(.*?\)', text))
        
        # UI elements
        ui_elements = len(list(re.finditer(r'\b(click|select|press|tap|choose)\s+["\']?([A-Z][A-Za-z\s]{0,20})["\']?', text, re.IGNORECASE)))
        
        # Count steps
        steps = len(re.findall(r'^\s*\d+\.\s+(.+)$', text, re.MULTILINE))
        
        # Count words
        words = len(re.findall(r'\b\w+\b', text))
        
        ui_ids = []
        step_ids = []
        
        if soup:
            ols = soup.find_all('ol')
            for ol in ols:
                if re.search(r'\b(click|select|press|tap|choose)\b', ol.get_text(), re.IGNORECASE):
                    ui_ids.append(ol.get('id'))
                step_ids.append(ol.get('id'))
        
        return {
            "image_count": images,
            "word_count": words,
            "ui_interactions": ui_elements,
            "step_count": steps,
            "ui_ids": ui_ids,
            "step_ids": step_ids
        }
