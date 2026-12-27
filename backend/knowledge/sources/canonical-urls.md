---
title: Consolidate duplicate URLs with canonicalization
publisher: Google Search Central
source_url: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
---
## Why canonical URLs matter
When the same or very similar content is reachable at several URLs, search engines choose one as the canonical version. Indicating your preferred URL helps consolidate signals and avoids duplicate-content confusion.

## How to specify a canonical
Add a link element with rel="canonical" in the head of the page pointing to the preferred URL. Use an absolute URL rather than a relative one. Other methods include redirects and listing the URL in a sitemap.

## Common mistakes
Declare only one canonical per page. Do not point a canonical at a URL that is blocked, redirects elsewhere, or returns an error. A canonical element placed in the body instead of the head is ignored. Conflicting canonical signals may be overridden by the search engine.
