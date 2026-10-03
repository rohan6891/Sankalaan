"""
latex.py — LaTeX source extractor
====================================
Structure comes from the markup itself (exact hints); the body is kept
as LaTeX (content_format='latex') so math, \\cite, figures, ... survive.
Supports the common front-matter styles of article / IEEEtran / acmart /
llncs / elsarticle.
"""

from __future__ import annotations

import re
from typing import Optional

from app.documents.extraction.base import DocumentBuilder, DocumentExtractor, decode_text
from app.documents.models import BlockKind, ExtractedDocument, SourceFormat

_COMMENT = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
_SECTION_LEVELS = {"section": 1, "subsection": 2, "subsubsection": 3}
_FRONT_ENVS = {"abstract": "Abstract", "keywords": "Keywords", "IEEEkeywords": "Index Terms"}

_MARKER = re.compile(
    r"\\(?P<sec>section|subsection|subsubsection)\*?\s*(?:\[[^\]]*\])?\s*(?=\{)"
    r"|\\begin\{(?P<env>abstract|keywords|IEEEkeywords|thebibliography)\}(?:\{[^}]*\})?"
    r"|\\end\{(?:abstract|keywords|IEEEkeywords|thebibliography)\}"
    r"|\\bibitem(?:\[[^\]]*\])?\{[^}]*\}"
    r"|\\keywords\s*(?=\{)"
    r"|\\maketitle"
)
_INLINE_CMD = re.compile(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}")
# commands whose argument is not readable text (footnotes, citation/label keys)
_DROP_CMD = re.compile(
    r"\\(?:thanks|inst|orcidID|email|footnote|cite[pt]?\*?|ref|eqref|label|bibitem)(?:\[[^\]]*\])?\{[^{}]*\}"
)


def read_braced(source: str, start: int) -> tuple[str, int]:
    """Content of the balanced {...} group starting at `start` ('{'), and the index after it."""
    if start >= len(source) or source[start] != "{":
        return "", start
    depth = 0
    for index in range(start, len(source)):
        char = source[index]
        if char == "{" and source[index - 1] != "\\":
            depth += 1
        elif char == "}" and source[index - 1] != "\\":
            depth -= 1
            if depth == 0:
                return source[start + 1 : index], index + 1
    return source[start + 1 :], len(source)


def plain(fragment: str) -> str:
    """Strip LaTeX markup from a short fragment (names, headings, affiliations)."""
    text = _DROP_CMD.sub("", fragment)
    previous = None
    while previous != text:  # unwrap nested \cmd{...}
        previous, text = text, _INLINE_CMD.sub(r"\1", text)
    text = re.sub(r"\\\\|\\newline|~", " ", text)
    text = re.sub(r"\\[a-zA-Z]+\*?", " ", text)
    text = text.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", text).strip(" ,;")


def _find_command_args(source: str, command: str) -> list[str]:
    args = []
    for match in re.finditer(rf"\\{command}\s*(?:\[[^\]]*\])?\s*(?=\{{)", source):
        content, _ = read_braced(source, match.end())
        args.append(content)
    return args


def _authors_and_affiliations(source: str) -> tuple[list[str], list[str]]:
    authors: list[str] = []
    affiliations: list[str] = []
    for block in _find_command_args(source, "author"):
        if "\\IEEEauthorblockN" in block:
            authors += [plain(a) for a in _find_command_args(block, "IEEEauthorblockN")]
            affiliations += [plain(a) for a in _find_command_args(block, "IEEEauthorblockA")]
            continue
        for part in re.split(r"\\and\b", block):
            lines = [plain(line) for line in re.split(r"\\\\", part)]
            lines = [line for line in lines if line]
            if lines:
                authors.append(lines[0])
                affiliations += lines[1:]
    for command in ("affiliation", "institute", "address"):
        for block in _find_command_args(source, command):
            affiliations += [plain(p) for p in re.split(r"\\and\b", block) if plain(p)]
    return [a for a in authors if a], list(dict.fromkeys(a for a in affiliations if a))


class LatexExtractor(DocumentExtractor):
    extensions = (".tex",)

    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        source = _COMMENT.sub("", decode_text(data, filename))
        begin, end = source.find("\\begin{document}"), source.find("\\end{document}")
        body = source[begin + len("\\begin{document}") : end if end != -1 else None] if begin != -1 else source

        builder = DocumentBuilder()
        titles = _find_command_args(source, "title")
        if titles:
            builder.add(plain(titles[0]), BlockKind.TITLE)
        authors, affiliations = _authors_and_affiliations(source)
        for author in authors:
            builder.add(author, BlockKind.AUTHOR)
        for affiliation in affiliations:
            builder.add(affiliation, BlockKind.AFFILIATION)

        body = self._strip_front_matter_commands(body)
        self._add_body(builder, body)
        return builder.build(filename, SourceFormat.LATEX, content_format="latex")

    @staticmethod
    def _strip_front_matter_commands(body: str) -> str:
        """Remove \\title/\\author/... already captured above."""
        for command in ("title", "author", "affiliation", "institute", "address", "date"):
            while True:
                match = re.search(rf"\\{command}\s*(?:\[[^\]]*\])?\s*(?=\{{)", body)
                if not match:
                    break
                _, after = read_braced(body, match.end())
                body = body[: match.start()] + body[after:]
        return body

    @staticmethod
    def _add_paragraphs(builder: DocumentBuilder, text: str) -> None:
        for paragraph in re.split(r"\n\s*\n", text):
            builder.add(paragraph)

    def _add_body(self, builder: DocumentBuilder, body: str) -> None:
        cursor = 0
        pending_bibitem: Optional[str] = None
        for match in _MARKER.finditer(body):
            if match.start() < cursor:
                continue  # inside an argument already consumed
            chunk = body[cursor : match.start()]
            if pending_bibitem is not None:
                # one reference entry per \bibitem, keeping the author's citation key
                builder.add(f"{pending_bibitem} {chunk.strip()}")
            else:
                self._add_paragraphs(builder, chunk)
            cursor = match.end()
            pending_bibitem = None
            token = match.group(0)

            if match.group("sec"):
                heading, cursor = read_braced(body, match.end())
                builder.add(plain(heading), BlockKind.HEADING, level=_SECTION_LEVELS[match.group("sec")])
            elif match.group("env") in _FRONT_ENVS:
                builder.add(_FRONT_ENVS[match.group("env")], BlockKind.HEADING, level=1)
            elif match.group("env") == "thebibliography":
                builder.add("References", BlockKind.HEADING, level=1)
            elif token.startswith("\\bibitem"):
                pending_bibitem = token
            elif token.startswith("\\keywords"):
                keywords, cursor = read_braced(body, match.end())
                builder.add("Keywords", BlockKind.HEADING, level=1)
                builder.add(plain(keywords))
        tail = body[cursor:]
        if pending_bibitem is not None:
            builder.add(f"{pending_bibitem} {tail.strip()}")
        else:
            self._add_paragraphs(builder, tail)
