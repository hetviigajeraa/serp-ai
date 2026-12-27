---
title: Introduction to robots.txt
publisher: Google Search Central
source_url: https://developers.google.com/search/docs/crawling-indexing/robots/intro
---
## What robots.txt does
A robots.txt file at the root of a site tells crawlers which URLs they may request. It is mainly used to manage crawler traffic and avoid overloading a site, not to keep a page out of Google.

## Robots.txt does not remove pages from search
A URL blocked in robots.txt can still be indexed if other pages link to it, usually without a description. To keep a page out of search results, allow crawling and use a noindex rule, or protect the page with authentication.

## File location and format
The file must be named robots.txt and sit at the root of the host, for example at the top level of the domain. It is a plain-text file made of groups that begin with a user-agent line followed by allow and disallow rules. A sitemap location can be declared with a sitemap line.

## Blocking resources
Blocking CSS or JavaScript files that a page needs to render can prevent search engines from understanding the page. Do not disallow resources required for rendering.
