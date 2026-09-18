import re
from typing import Dict, Any

class ReadabilityExtractor:
    """
    Extracts readability signals from a markdown document.
    """
    def extract(self, text: str) -> Dict[str, Any]:
        # Filter out markdown tables and code blocks from readability analysis
        # to prevent them from being treated as massive run-on sentences.
        filtered_text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
        filtered_lines = [line for line in filtered_text.split('\n') if not line.strip().startswith('|')]
        filtered_text = '\n'.join(filtered_lines)
        
        # Split into sentences by punctuation OR newlines (since newlines represent block elements in our markdown converter)
        sentences = []
        for block in filtered_text.split('\n'):
            if not block.strip():
                continue
            # Split each block by punctuation
            block_sents = [s.strip() for s in re.split(r'[.!?]+(?:[\s]+|$)', block) if s.strip()]
            sentences.extend(block_sents)
        total_sentences = len(sentences)
        
        words = re.findall(r'\b\w+\b', text)
        total_words = len(words)
        
        avg_sentence_length = total_words / total_sentences if total_sentences > 0 else 0
        
        # Count sentences with more than 20 words
        long_sentences = sum(1 for s in sentences if len(re.findall(r'\b\w+\b', s)) > 20)
        
        # Passive voice heuristic
        passive_matches = len(re.findall(r'\b(is|are|was|were|be|been|being)\s+\w+ed\b', text, re.IGNORECASE))
        
        return {
            "total_sentences": total_sentences,
            "total_words": total_words,
            "average_sentence_length": avg_sentence_length,
            "long_sentences": long_sentences,
            "passive_voice_count": passive_matches
        }
