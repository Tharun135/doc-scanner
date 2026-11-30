"""AST-aware Markdown parsing shared by the Flask and FastAPI apps."""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from markdown_it import MarkdownIt
from mdit_py_plugins.admon import admon_plugin
from mdit_py_plugins.front_matter import front_matter_plugin


@dataclass
class ProseBlock:
    block_index: int
    tag_name: str
    raw_markdown: str
    start_line: int
    end_line: int
    clean_text: str  # inline code replaced by {CODE_N} placeholders
    html_render: str
    code_tokens: Dict[str, str] = field(default_factory=dict)

    def restored_text(self) -> str:
        text = self.clean_text
        for key, value in self.code_tokens.items():
            text = text.replace(key, value)
        return text


def build_md_parser() -> MarkdownIt:
    return (
        MarkdownIt("commonmark", {"breaks": False, "html": True})
        .enable(["table", "strikethrough"])
        .use(front_matter_plugin)
        .use(admon_plugin)
    )


def parse_markdown_ast(md_text: str) -> Tuple[str, List[ProseBlock]]:
    """Return (rendered HTML, prose blocks excluding frontmatter, code, HTML and image-only blocks)."""
    md = build_md_parser()
    tokens = md.parse(md_text)
    lines = md_text.splitlines(keepends=True)
    full_html = md.render(md_text)

    blocks: List[ProseBlock] = []
    block_tags = {"paragraph_open": "p", "th_open": "th", "td_open": "td"}

    for i, tok in enumerate(tokens):
        if tok.type == "heading_open":
            tag = tok.tag
        elif tok.type in block_tags:
            tag = block_tags[tok.type]
        else:
            continue

        inline = tokens[i + 1] if i + 1 < len(tokens) else None
        if not inline or inline.type != "inline" or not inline.children:
            continue
        if all(c.type == "image" or not c.content.strip() for c in inline.children):
            continue

        parts: List[str] = []
        code_map: Dict[str, str] = {}
        for child in inline.children:
            if child.type == "code_inline":
                key = f"{{CODE_{len(code_map)}}}"
                code_map[key] = f"`{child.content}`"
                parts.append(key)
            elif child.type in ("softbreak", "hardbreak"):
                parts.append(" ")
            elif child.type == "text":
                parts.append(child.content)

        clean_text = re.sub(r"\s+", " ", "".join(parts)).strip()
        if not clean_text:
            continue

        # Table cells have no map of their own; fall back to the inline token's map
        start, end = tok.map or inline.map or (0, 0)
        blocks.append(
            ProseBlock(
                block_index=len(blocks),
                tag_name=tag,
                raw_markdown="".join(lines[start:end]).strip(),
                start_line=start,
                end_line=end,
                clean_text=clean_text,
                html_render=md.renderer.renderInline(inline.children, md.options, {}),
                code_tokens=code_map,
            )
        )

    return full_html, blocks
