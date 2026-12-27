"""Plain-English wording for every issue type, written for people with no marketing or technical background.

Each entry: (headline, why you should care, effort, who). Wording avoids ranking promises - fixes help search engines
and visitors understand your site, they do not guarantee higher positions.
effort: "quick" (about 15 minutes) | "moderate" (an hour or two) | "technical" (usually needs a developer)
"""
from __future__ import annotations

PLAIN: dict[str, tuple[str, str, str, str]] = {
    # --- Can Google reach your pages? (technical)
    "HTTP_5XX_PAGE": ("Some pages are crashing", "Visitors and Google see an error instead of your page, so it cannot be shown in search.", "technical", "developer"),
    "HTTP_4XX_PAGE": ("Some pages cannot be found", "People who click these addresses land on an error page, and Google drops them from search.", "moderate", "you"),
    "BROKEN_INTERNAL_LINK": ("Links on your site lead nowhere", "Visitors hit dead ends, and Google wastes time on pages that do not exist.", "moderate", "you"),
    "BROKEN_EXTERNAL_LINK": ("Links to other websites are dead", "Dead links make your page look neglected and frustrate readers.", "quick", "you"),
    "REDIRECT_CHAIN": ("Some links take several detours", "Each extra hop slows the page down and can make Google give up early.", "technical", "developer"),
    "REDIRECT_LOOP": ("Some addresses loop forever", "Nobody can open these pages - they spin in a circle and fail.", "technical", "developer"),
    "ROBOTS_TXT_MISSING": ("No instructions file for search engines", "A small file called robots.txt tells search engines where they may look. It is not required, but it is good practice.", "quick", "you"),
    "ROBOTS_BLOCKS_ALL": ("Your site tells Google to stay away", "A setting is telling search engines not to visit your site at all, so it can disappear from search results.", "quick", "developer"),
    "SITEMAP_MISSING": ("No site map for search engines", "A sitemap is a list of your pages that helps Google discover all of them, especially new ones.", "quick", "you"),
    "SITEMAP_INVALID_URL": ("Your site map lists pages that do not work", "The list you give Google contains addresses that fail or redirect, which wastes its attention.", "moderate", "you"),
    "CANONICAL_MISSING": ("Pages do not say which version is the main one", "When the same page can be reached at several addresses, Google has to guess which one to show.", "moderate", "developer"),
    "CANONICAL_MULTIPLE": ("Pages name more than one main version", "Conflicting instructions confuse search engines about which address to use.", "technical", "developer"),
    "CANONICAL_BROKEN": ("The 'main version' of a page points to a broken address", "You are telling Google to prefer an address that does not work.", "technical", "developer"),
    "NOINDEX_PAGE": ("Some pages are hidden from Google on purpose", "A 'do not show in search' tag is on these pages. That is right for private pages and a mistake for pages you want customers to find.", "quick", "you"),
    "NOINDEX_IN_SITEMAP": ("Pages are listed for Google and hidden from it at the same time", "Your site sends mixed signals: 'please look at this page' and 'do not show this page'.", "moderate", "developer"),
    "DUPLICATE_URL_VARIANT": ("The same page exists at several addresses", "Google may split attention between copies instead of showing the best one.", "technical", "developer"),
    "HTTPS_NOT_USED": ("Your site is not using the secure padlock (HTTPS)", "Browsers warn visitors that the site is 'Not secure', which hurts trust, and Google prefers secure sites.", "technical", "developer"),
    "HTTP_NOT_REDIRECTED": ("The insecure version of your site is still reachable", "Visitors can land on the unsecured address instead of being sent to the padlock version.", "moderate", "developer"),
    "MIXED_CONTENT": ("Secure pages load some items insecurely", "Browsers may block or warn about images or scripts that are not loaded securely.", "moderate", "developer"),
    "MISSING_VIEWPORT": ("Pages are not set up for phones", "Without this setting, pages can look tiny and unreadable on a mobile screen.", "quick", "developer"),
    "MISSING_LANG": ("Pages do not declare their language", "Browsers, screen readers and search engines use the language to present the page correctly.", "quick", "developer"),
    # --- Do pages explain themselves? (on_page)
    "TITLE_MISSING": ("Pages have no title", "The title is the blue headline people see in Google. Without it Google invents one, often badly.", "quick", "you"),
    "MULTIPLE_TITLE_TAGS": ("Pages have more than one title", "Search engines may pick the wrong headline to show.", "moderate", "developer"),
    "TITLE_DUPLICATE": ("Several pages share the same title", "Identical headlines make pages look the same in search results, so people cannot tell them apart.", "quick", "you"),
    "TITLE_TOO_SHORT": ("Some page titles are too short", "A short title wastes the chance to tell people what the page offers.", "quick", "you"),
    "TITLE_TOO_LONG": ("Some page titles are too long", "Long titles get cut off in search results, hiding the end of your message.", "quick", "you"),
    "META_DESC_MISSING": ("Pages have no search description", "The short text under your title in Google is missing, so Google picks random text from the page.", "quick", "you"),
    "META_DESC_DUPLICATE": ("Several pages share the same search description", "The text under your headline looks identical across pages, so none of them stands out.", "quick", "you"),
    "META_DESC_LENGTH": ("Search descriptions are too short or too long", "Descriptions of the wrong length get cut off or leave space unused in search results.", "quick", "you"),
    "H1_MISSING": ("Pages have no main heading", "The main heading tells visitors and Google what the page is about.", "quick", "you"),
    "H1_MULTIPLE": ("Pages have more than one main heading", "Competing main headings blur what the page is about.", "quick", "you"),
    "HEADING_SKIP": ("Headings skip levels", "Headings work like an outline; skipping levels makes pages harder to read and to understand for screen readers.", "quick", "you"),
    "IMG_ALT_MISSING": ("Images have no description text", "Blind visitors and search engines cannot tell what the picture shows, so it cannot appear in image search.", "moderate", "you"),
    "FEW_INTERNAL_LINKS": ("Pages barely link to other pages", "Links guide visitors and Google to your other pages; pages with few links become dead ends.", "moderate", "you"),
    "TITLE_CONTENT_MISMATCH": ("A page title does not match what the page says", "When the headline promises something else, visitors leave quickly and Google may rewrite it.", "quick", "you"),
    "OG_TAGS_MISSING": ("Links to your pages look plain when shared", "Without preview settings, shared links on WhatsApp or Facebook show no proper picture or title.", "moderate", "developer"),
    # --- Is your content useful? (content)
    "THIN_CONTENT": ("Some pages have very little text", "Pages with almost no words give Google and visitors little reason to pay attention.", "moderate", "you"),
    "DUPLICATE_CONTENT": ("Some pages are exact copies of each other", "Google usually shows only one copy, and may not pick the one you prefer.", "moderate", "you"),
    "NEAR_DUPLICATE_CONTENT": ("Many pages are almost identical", "Very similar pages compete with each other. Online shops often get this when product pages share the same wording.", "moderate", "you"),
    "KEYWORD_STUFFING": ("A word is repeated too often", "Repeating the same words unnaturally reads badly and search engines may treat it as spam.", "quick", "you"),
    "POOR_CONTENT_STRUCTURE": ("Text is hard to scan", "Long blocks of text without headings are hard to read on a screen.", "moderate", "you"),
    "STALE_CONTENT": ("Content looks out of date", "Old information can lose visitors' trust and may be shown less often.", "moderate", "you"),
    "CONTENT_GAP": ("Pages miss topics people look for", "Covering the questions your customers ask makes a page more useful to them.", "moderate", "you"),
    "INTENT_MISALIGNMENT": ("A page does not match what people want when they find it", "If people expect to buy and find an essay (or the reverse), they leave.", "moderate", "you"),
    # --- Targeting the right words? (keyword)
    "KEYWORD_CANNIBALIZATION": ("Several pages compete for the same search", "When many pages target the same words, they fight each other instead of one page ranking well.", "moderate", "you"),
    "PRIMARY_KEYWORD_NOT_IN_TITLE": ("The page's main topic is not in its title", "Putting the words people search for in the title helps them recognise the page as relevant.", "quick", "you"),
    "PRIMARY_KEYWORD_NOT_IN_H1": ("The page's main topic is not in its main heading", "The heading should say clearly what the page is about.", "quick", "you"),
    # --- Is your site fast? (performance)
    "PERF_SCORE_POOR": ("Your site is slow", "Slow pages lose visitors before they see anything, especially on phones.", "technical", "developer"),
    "PERF_SCORE_NEEDS_IMPROVEMENT": ("Your site could be faster", "Speed is acceptable but not great; faster pages keep more visitors.", "technical", "developer"),
    "LCP_POOR": ("The main part of the page appears slowly", "Visitors stare at a blank or half-loaded page for too long.", "technical", "developer"),
    "INP_POOR": ("The page reacts slowly to taps and clicks", "Buttons feel laggy, which frustrates visitors.", "technical", "developer"),
    "CLS_POOR": ("The page jumps around while loading", "Content shifts under visitors' fingers, causing mis-clicks.", "technical", "developer"),
    "LARGE_IMAGE": ("Some images are much bigger than needed", "Heavy pictures slow the page down, which costs visitors on mobile data.", "moderate", "you"),
    "IMG_NO_DIMENSIONS": ("Images do not reserve their space", "The page jumps as pictures load because it did not know how big they would be.", "moderate", "developer"),
    "RENDER_BLOCKING_RESOURCES": ("Some files delay the page from appearing", "The browser waits for these files before it shows anything.", "technical", "developer"),
    # --- Easy to navigate? (structural)
    "ORPHAN_PAGE": ("Some pages are not linked from anywhere", "Visitors cannot reach these pages by clicking, and Google may never find them.", "moderate", "you"),
    "DEEP_PAGE": ("Some pages are buried many clicks deep", "The deeper a page is hidden, the less likely visitors and Google are to find it.", "moderate", "you"),
    "LOW_INLINKS": ("Some pages get very few links from your own site", "Pages that nothing points to look unimportant to search engines.", "moderate", "you"),
    "URL_TOO_LONG": ("Some page addresses are very long", "Long addresses are harder to read, share and remember.", "technical", "developer"),
    "URL_UNFRIENDLY": ("Some page addresses are hard to read", "Addresses full of codes are harder for people to trust and share.", "technical", "developer"),
    "STRUCTURED_DATA_MISSING": ("Pages do not describe themselves in a form Google reads", "Extra hidden information (prices, reviews, product names) can make your result stand out in Google.", "moderate", "developer"),
    "STRUCTURED_DATA_INVALID": ("The hidden descriptions have errors", "Google may ignore information that contains mistakes.", "technical", "developer"),
}

AREAS: dict[str, dict] = {
    "technical": {"label": "Can Google find and reach your pages?", "icon": "search"},
    "on_page": {"label": "Do your pages explain themselves clearly?", "icon": "type"},
    "content": {"label": "Is your content useful and unique?", "icon": "file-text"},
    "keyword": {"label": "Are you using the words customers search for?", "icon": "key"},
    "performance": {"label": "Is your site fast?", "icon": "gauge"},
    "structural": {"label": "Is your site easy to move around?", "icon": "network"},
}

EFFORT_LABEL = {"quick": "Quick fix (about 15 minutes)", "moderate": "Takes an hour or two", "technical": "Needs a developer"}
WHO_LABEL = {"you": "You can do this", "developer": "Ask your web developer"}


def plain_for(code: str, fallback_title: str = "", fallback_why: str = "") -> dict:
    t = PLAIN.get(code)
    if not t:
        return {"headline": fallback_title, "why": fallback_why, "effort": "moderate", "effort_label": EFFORT_LABEL["moderate"],
                "who": "developer", "who_label": WHO_LABEL["developer"]}
    h, why, effort, who = t
    return {"headline": h, "why": why, "effort": effort, "effort_label": EFFORT_LABEL[effort], "who": who, "who_label": WHO_LABEL[who]}


def grade(score: float | None) -> dict:
    """Map the internal 0-100 heuristic to a plain label. This is a summary of this tool's own checks, not a Google score."""
    if score is None:
        return {"letter": "-", "label": "Not scored yet", "tone": "neutral",
                "sentence": "Run an audit to see how your site is doing."}
    for floor, letter, label, tone, sentence in (
        (90, "A", "Excellent", "good", "Your site is in great shape. Only small improvements remain."),
        (80, "B", "Good", "good", "Your site is in good shape, with a few things worth fixing."),
        (65, "C", "Needs work", "warn", "Your site works, but several problems are holding it back."),
        (50, "D", "Poor", "bad", "Your site has many problems that make it hard for customers to find and use."),
        (0, "F", "Critical", "bad", "Your site has serious problems that need attention first."),
    ):
        if score >= floor:
            return {"letter": letter, "label": label, "tone": tone, "sentence": sentence}
    return {"letter": "F", "label": "Critical", "tone": "bad", "sentence": "Your site has serious problems that need attention first."}
