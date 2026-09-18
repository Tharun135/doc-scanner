import re

class MarkdownParser:
    """
    Parses a Markdown document and returns a structured representation
    that can be easily consumed by signal extractors.
    """
    def __init__(self, text: str):
        self.raw_text = text
        self.lines = text.split('\n')
        self.clean_text = self._strip_markdown(self.raw_text)

    def _strip_markdown(self, text: str) -> str:
        # A simple strip of common markdown syntax for word/sentence counting
        text = re.sub(r'^#+\s', '', text, flags=re.MULTILINE)
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'\*(.*?)\*', r'\1', text)
        text = re.sub(r'`(.*?)`', r'\1', text)
        text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)
        text = re.sub(r'!\[(.*?)\]\(.*?\)', r'\1', text)
        text = re.sub(r'^>\s*', '', text, flags=re.MULTILINE)
        return text
