---
title: HTTPS as a page experience signal
publisher: Google Search Central
source_url: https://developers.google.com/search/docs/appearance/page-experience
---
## HTTPS is a lightweight ranking signal
Google has described HTTPS as a lightweight ranking signal. Serving a page over HTTPS protects the integrity and confidentiality of data between the visitor and the site, and browsers label plain-HTTP pages as not secure.

## Serve one preferred protocol
Redirect HTTP URLs to their HTTPS equivalents with a permanent server-side redirect so that signals consolidate on the HTTPS version. Avoid leaving both versions reachable as separate duplicates.

## Avoid mixed content
An HTTPS page that loads scripts, styles, or images over HTTP is mixed content. Browsers may block these resources, which can break layout or functionality and weakens the security guarantee of the page.
