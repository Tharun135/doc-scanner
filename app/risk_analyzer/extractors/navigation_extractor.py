import re
from typing import Dict, Any

class NavigationExtractor:
    """
    Extracts navigation-related signals from a markdown document.
    """
    def extract(self, text: str) -> Dict[str, Any]:
        headings = re.findall(r'^(#{1,6})\s+(.+)$', text, re.MULTILINE)
        
        has_h1 = any(len(h[0]) == 1 for h in headings)
        
        heading_names = [h[1].strip().lower() for h in headings]
        duplicate_headings = len(heading_names) - len(set(heading_names))
        
        # Identify long sections without visual breaks (headings, lists, notes)
        lines = text.split('\n')
        max_lines_without_heading = 0
        current_lines = 0
        
        for line in lines:
            stripped = line.strip()
            
            # Headings, lists, blockquotes, and callouts act as visual section breaks
            is_visual_break = (
                re.match(r'^#{1,6}\s', line) or         # Heading
                re.match(r'^[\-\*\+]\s', stripped) or   # Unordered list
                re.match(r'^\d+\.\s', stripped) or      # Ordered list
                stripped.startswith('>') or             # Blockquote
                stripped.startswith('!!!') or           # Admonition/Callout
                stripped.startswith('```') or           # Code block
                stripped.startswith('|')                # Markdown Table
            )
            
            if is_visual_break:
                if current_lines > max_lines_without_heading:
                    max_lines_without_heading = current_lines
                current_lines = 0
            elif stripped:  # Only count non-empty lines of text
                current_lines += 1
                
        cross_references = len(re.findall(r'\[.*?\]\(.*?\)', text))
        
        return {
            "has_h1": has_h1,
            "duplicate_headings_count": duplicate_headings,
            "max_lines_without_heading": max_lines_without_heading,
            "cross_references_count": cross_references,
            "heading_count": len(headings)
        }
