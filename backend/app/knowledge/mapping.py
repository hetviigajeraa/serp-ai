"""Which guideline documents are relevant to which diagnosed issue types."""
from __future__ import annotations

# MISSING_LANG maps to [] on purpose: no guideline note covers it, so it is shown without references.
ISSUE_DOCS: dict[str, list[str]] = {
    "HTTP_5XX_PAGE": ["http-status-codes"], "HTTP_4XX_PAGE": ["http-status-codes"],
    "BROKEN_INTERNAL_LINK": ["http-status-codes", "link-text"], "BROKEN_EXTERNAL_LINK": ["http-status-codes", "link-text"],
    "REDIRECT_CHAIN": ["http-status-codes"], "REDIRECT_LOOP": ["http-status-codes"],
    "ROBOTS_TXT_MISSING": ["robots-txt"], "ROBOTS_BLOCKS_ALL": ["robots-txt"],
    "SITEMAP_MISSING": ["sitemaps"], "SITEMAP_INVALID_URL": ["sitemaps"],
    "CANONICAL_MISSING": ["canonical-urls"], "CANONICAL_MULTIPLE": ["canonical-urls"], "CANONICAL_BROKEN": ["canonical-urls"],
    "NOINDEX_PAGE": ["robots-txt"], "NOINDEX_IN_SITEMAP": ["sitemaps", "robots-txt"],
    "DUPLICATE_URL_VARIANT": ["canonical-urls"],
    "HTTPS_NOT_USED": ["https-ranking"], "HTTP_NOT_REDIRECTED": ["https-ranking", "http-status-codes"], "MIXED_CONTENT": ["https-ranking"],
    "MISSING_VIEWPORT": ["mobile-viewport"], "MISSING_LANG": [],
    "TITLE_MISSING": ["title-links"], "MULTIPLE_TITLE_TAGS": ["title-links"], "TITLE_DUPLICATE": ["title-links"],
    "TITLE_TOO_SHORT": ["title-links"], "TITLE_TOO_LONG": ["title-links"],
    "META_DESC_MISSING": ["meta-descriptions"], "META_DESC_DUPLICATE": ["meta-descriptions"], "META_DESC_LENGTH": ["meta-descriptions"],
    "H1_MISSING": ["headings"], "H1_MULTIPLE": ["headings"], "HEADING_SKIP": ["headings"],
    "IMG_ALT_MISSING": ["image-alt-text"], "FEW_INTERNAL_LINKS": ["link-text"],
    "TITLE_CONTENT_MISMATCH": ["title-links", "helpful-content"], "OG_TAGS_MISSING": ["title-links"],
    "THIN_CONTENT": ["helpful-content"], "DUPLICATE_CONTENT": ["canonical-urls", "helpful-content"],
    "NEAR_DUPLICATE_CONTENT": ["canonical-urls", "helpful-content"], "KEYWORD_STUFFING": ["keyword-stuffing"],
    "POOR_CONTENT_STRUCTURE": ["headings", "helpful-content"], "STALE_CONTENT": ["helpful-content"],
    "CONTENT_GAP": ["helpful-content"], "INTENT_MISALIGNMENT": ["helpful-content"],
    "KEYWORD_CANNIBALIZATION": ["helpful-content", "canonical-urls"],
    "PRIMARY_KEYWORD_NOT_IN_TITLE": ["title-links"], "PRIMARY_KEYWORD_NOT_IN_H1": ["headings"],
    "PERF_SCORE_POOR": ["core-web-vitals"], "PERF_SCORE_NEEDS_IMPROVEMENT": ["core-web-vitals"],
    "LCP_POOR": ["core-web-vitals"], "INP_POOR": ["core-web-vitals"], "CLS_POOR": ["core-web-vitals"],
    "LARGE_IMAGE": ["core-web-vitals", "image-alt-text"], "IMG_NO_DIMENSIONS": ["core-web-vitals"],
    "RENDER_BLOCKING_RESOURCES": ["core-web-vitals"],
    "ORPHAN_PAGE": ["link-text", "sitemaps"], "DEEP_PAGE": ["link-text"], "LOW_INLINKS": ["link-text"],
    "URL_TOO_LONG": ["canonical-urls"], "URL_UNFRIENDLY": ["canonical-urls"],
    "STRUCTURED_DATA_MISSING": ["structured-data"], "STRUCTURED_DATA_INVALID": ["structured-data"],
}


def docs_for_issue(code: str) -> list[str] | None:
    """None = unknown code (search everything); [] = deliberately no references."""
    return ISSUE_DOCS.get(code)
