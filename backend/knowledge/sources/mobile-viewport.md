---
title: Mobile-friendly pages and the viewport meta tag
publisher: Google Search Central and MDN
source_url: https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing
---
## Mobile-first indexing
Google predominantly uses the mobile version of a page's content for indexing and ranking. Pages should work well on small screens and present the same primary content as the desktop version.

## Configure the viewport
Add a viewport meta tag in the head, typically with width set to device-width and initial-scale set to 1, so that mobile browsers render the page at device width instead of a zoomed-out desktop layout.

## Avoid blocking zoom
Setting user-scalable to no or a maximum scale of 1 stops people from zooming, which harms accessibility and should be avoided.
