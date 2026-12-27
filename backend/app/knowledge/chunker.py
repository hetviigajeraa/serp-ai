"""Section-aligned chunking with stable chunk ids."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DocMeta:
    slug: str
    title: str
    publisher: str
    source_url: str


@dataclass(frozen=True)
class Chunk:
    chunk_id: str          # '<slug>#<nn>' - stable while the document text is unchanged
    doc_slug: str
    section: str
    content: str           # what gets embedded and shown to the LLM
    content_hash: str
    token_estimate: int


def estimate_tokens(text: str) -> int:
    """~1.3 tokens per word is a good-enough estimate for English guideline text."""
    return -(-int(len(text.split()) * 13) // 10)


_FM = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", re.S)


def parse_document(raw: str, slug: str) -> tuple[DocMeta, str]:
    m = _FM.match(raw)
    if not m:
        raise ValueError(f"{slug}: missing frontmatter")
    fm: dict[str, str] = {}
    for line in m.group(1).splitlines():
        i = line.find(":")
        if i > 0:
            fm[line[:i].strip()] = line[i + 1:].strip()
    for k in ("title", "publisher", "source_url"):
        if not fm.get(k):
            raise ValueError(f'{slug}: frontmatter field "{k}" is required')
    return DocMeta(slug, fm["title"], fm["publisher"], fm["source_url"]), m.group(2)


def _split_long(text: str, max_tokens: int, overlap_sentences: int = 1) -> list[str]:
    if estimate_tokens(text) <= max_tokens:
        return [text]
    sentences = [s.strip() for s in re.findall(r"[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$", text)] or [text]
    out: list[str] = []
    cur: list[str] = []
    for s in sentences:
        cur.append(s)
        if estimate_tokens(" ".join(cur)) >= max_tokens:
            out.append(" ".join(cur))
            cur = cur[-overlap_sentences:]
    if cur:
        tail = " ".join(cur)
        if not out or not out[-1].endswith(tail):
            out.append(tail)
    return out


def chunk_document(raw: str, slug: str, max_tokens: int = 220) -> tuple[DocMeta, list[Chunk]]:
    meta, body = parse_document(raw, slug)
    sections = [s.strip() for s in re.split(r"^##\s+", body, flags=re.M) if s.strip()]
    chunks: list[Chunk] = []
    n = 0
    for sec in sections:
        nl = sec.find("\n")
        heading = (sec if nl == -1 else sec[:nl]).strip()
        text = re.sub(r"\s+", " ", "" if nl == -1 else sec[nl + 1:]).strip()
        if not text:
            continue
        for piece in _split_long(text, max_tokens):
            n += 1
            content = f"{meta.title} - {heading}\n{piece}"
            chunks.append(Chunk(
                chunk_id=f"{slug}#{n:02d}", doc_slug=slug, section=heading, content=content,
                content_hash=hashlib.sha256(content.encode()).hexdigest(),
                token_estimate=estimate_tokens(content)))
    if not chunks:
        raise ValueError(f"{slug}: produced no chunks")
    return meta, chunks
