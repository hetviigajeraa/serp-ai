"""Apply approved, supported corrections to HTML and build downloadable patches.

Patches are applied to HTML documents only through explicitly authorized
integrations (see integrations.py). Otherwise SERP AI produces downloadable
correction files and a unified diff.
"""
from __future__ import annotations

import difflib
import json
from typing import Any

from bs4 import BeautifulSoup

SUPPORTED_OPERATIONS = {"set_title", "set_meta_description", "set_image_alts", "set_canonical", "insert_json_ld",
                        "insert_h1", "set_lang", "insert_viewport", "replace_link"}


class PatchError(ValueError):
    pass


def _soup(html: str) -> BeautifulSoup:
    try:
        return BeautifulSoup(html, "lxml")
    except Exception:  # pragma: no cover
        return BeautifulSoup(html, "html.parser")


def _ensure_head(soup: BeautifulSoup):
    if soup.head is None:
        head = soup.new_tag("head")
        if soup.html is None:
            raise PatchError("Document has no <html> element")
        soup.html.insert(0, head)
    return soup.head


def apply_operation(html: str, patch: dict[str, Any]) -> str:
    op = patch.get("operation")
    if op not in SUPPORTED_OPERATIONS:
        raise PatchError(f"Operation '{op}' cannot be applied automatically")
    soup = _soup(html)
    head = _ensure_head(soup)
    if op == "set_title":
        title = soup.find("title")
        if title is None:
            title = soup.new_tag("title")
            head.insert(0, title)
        title.string = patch["value"]
        for extra in soup.find_all("title")[1:]:
            extra.decompose()
    elif op == "set_meta_description":
        meta = soup.find("meta", attrs={"name": "description"})
        if meta is None:
            meta = soup.new_tag("meta", attrs={"name": "description"})
            head.append(meta)
        meta["content"] = patch["value"]
    elif op == "set_canonical":
        links = [l for l in soup.find_all("link") if "canonical" in (l.get("rel") or [])]
        for extra in links[1:]:
            extra.decompose()
        link = links[0] if links else soup.new_tag("link", attrs={"rel": "canonical"})
        link["href"] = patch["value"]
        if not links:
            head.append(link)
    elif op == "insert_json_ld":
        script = soup.new_tag("script", attrs={"type": "application/ld+json"})
        script.string = json.dumps(patch["value"], indent=2)
        head.append(script)
    elif op == "insert_viewport":
        if soup.find("meta", attrs={"name": "viewport"}) is None:
            head.append(soup.new_tag("meta", attrs={"name": "viewport", "content": "width=device-width, initial-scale=1"}))
    elif op == "set_lang":
        if soup.html is None:
            raise PatchError("Document has no <html> element")
        soup.html["lang"] = patch.get("value") or "en"
    elif op == "insert_h1":
        if soup.find("h1") is None:
            body = soup.body or soup.html
            main = body.find("main") or body
            h1 = soup.new_tag("h1")
            h1.string = patch["value"]
            main.insert(0, h1)
    elif op == "set_image_alts":
        wanted = {i["src"]: i["alt"] for i in patch.get("images", [])}
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or ""
            for key, alt in wanted.items():
                if key == src or key.endswith(src.lstrip("./")) and src:
                    if not img.has_attr("alt"):
                        img["alt"] = alt
    elif op == "replace_link":
        old, new = patch["old"], patch["new"]
        for a in soup.find_all("a", href=True):
            if a["href"] == old or (old.endswith(a["href"]) and a["href"].startswith("/")):
                a["href"] = new
    return str(soup)


def unified_diff(original: str, patched: str, path: str = "page.html") -> str:
    return "".join(difflib.unified_diff(original.splitlines(keepends=True), patched.splitlines(keepends=True),
                                        fromfile=f"a/{path}", tofile=f"b/{path}", n=2))


def build_patch_bundle(recommendation: dict, original_html: str | None) -> dict[str, str]:
    """Files offered for download when no live integration is authorized."""
    files: dict[str, str] = {}
    patch = recommendation.get("patch")
    slug = recommendation.get("code", "fix").lower()
    readme = [f"SERP AI correction — {recommendation.get('title')}", f"Page: {recommendation.get('url')}", "",
              "Original:", str(recommendation.get("original_state") or ""), "", "Proposed:",
              str(recommendation.get("proposed_state") or ""), "", f"Reason: {recommendation.get('reason')}",
              f"Verify: {recommendation.get('verification_method')}"]
    files[f"{slug}-instructions.txt"] = "\n".join(readme)
    if patch and patch.get("operation") == "insert_json_ld":
        files[f"{slug}.jsonld"] = json.dumps(patch["value"], indent=2)
    if patch and original_html and patch.get("operation") in SUPPORTED_OPERATIONS:
        try:
            patched = apply_operation(original_html, patch)
            files[f"{slug}.diff"] = unified_diff(original_html, patched) or "(no textual change)"
            files[f"{slug}-patched.html"] = patched
        except PatchError as exc:
            files[f"{slug}-note.txt"] = f"Automatic patch not possible: {exc}"
    return files
