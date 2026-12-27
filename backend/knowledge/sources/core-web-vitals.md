---
title: Core Web Vitals
publisher: web.dev (Google) and Google Search Central
source_url: https://web.dev/articles/vitals
---
## Largest Contentful Paint (LCP)
LCP measures loading performance: the time until the largest content element in the viewport is rendered. To provide a good user experience, LCP should occur within 2.5 seconds of when the page first starts loading, measured at the 75th percentile of page loads. Values above 4 seconds are considered poor.

## Cumulative Layout Shift (CLS)
CLS measures visual stability: how much visible content shifts unexpectedly while the page loads. A good CLS score is 0.1 or less at the 75th percentile. Values above 0.25 are considered poor. Reserving space for images, ads and embeds helps avoid layout shifts.

## Interaction to Next Paint (INP)
INP measures responsiveness to user interactions. A good INP is 200 milliseconds or less at the 75th percentile; above 500 milliseconds is poor.

## Field and lab data
Thresholds apply to real-user field data at the 75th percentile. Lab tools such as Lighthouse give diagnostic estimates and may differ from field results.
