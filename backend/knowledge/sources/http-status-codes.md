---
title: HTTP status codes and Google Search
publisher: Google Search Central
source_url: https://developers.google.com/search/docs/crawling-indexing/http-network-errors
---
## A 200 response means the page can be indexed
A page that returns HTTP 200 with content is eligible for indexing. Google processes the returned content for pages that respond successfully.

## Redirects
A permanent redirect (301 or 308) tells search engines that the target URL is the new location and that the redirect should be treated as a strong signal for the canonical. Temporary redirects (302, 307) are a weaker signal. Long redirect chains waste crawl effort and slow users; point links directly at the final URL.

## Client and server errors
4xx responses indicate that the content is not available at the URL and 5xx responses indicate a server problem. Pages that return these codes are generally not indexed or are dropped from the index. A page that shows an error message but returns 200 is a soft 404 and should return a real 404 or 410 status instead.
