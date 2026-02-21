from bs4 import BeautifulSoup
import requests


# Standard headers to fetch a website
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36"
}


# --- Playwright (for JS-rendered sites): install with `pip install playwright` then `playwright install chromium` ---
# Uses async API so it works inside Jupyter's asyncio loop. Callers use sync wrapper below.

# Common selectors for cookie/consent "Accept" buttons (try in order; first match wins)
_COOKIE_ACCEPT_SELECTORS = [
    'button:has-text("Accept all")',
    'button:has-text("Accept All")',
    'button:has-text("Accept")',
    '[data-action="accept"]',
    '[data-testid="accept-cookies"]',
    'a:has-text("Accept")',
    '.cookie-accept',
    '#accept-cookies',
    '[id*="accept"]',
    '[class*="accept"]',
]


async def _playwright_fetch_html_async(url, timeout_ms=30_000, wait_until="domcontentloaded", accept_cookies=True):
    """Fetch full HTML after JavaScript runs. Handles cookie consent when accept_cookies=True."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
       # Realistic context so sites don't show "enable JavaScript" / bot blocks
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=headers["User-Agent"],
            java_script_enabled=True,
            locale="en-US",
        )
        page = await context.new_page()
        await page.goto(url, timeout=timeout_ms, wait_until=wait_until)
        # Dismiss cookie/consent banners so we get real content
        if accept_cookies:
            for selector in _COOKIE_ACCEPT_SELECTORS:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible(timeout=2_000):
                        await btn.click(timeout=2_000)
                        await page.wait_for_load_state("domcontentloaded", timeout=3_000)
                        break
                except Exception:
                    continue
        html = await page.content()
        await context.close()
        await browser.close()
    return html


def _playwright_fetch_html(url, timeout_ms=30_000, wait_until="domcontentloaded"):
    """Sync wrapper. In Jupyter, run nest_asyncio.apply() once before using Playwright fetchers."""
    import asyncio
    return asyncio.run(_playwright_fetch_html_async(url, timeout_ms, wait_until))


def fetch_website_contents_playwright(url, max_chars=2_000):
    """
    Same as fetch_website_contents but uses a real browser (Playwright).
    Use this for JavaScript-heavy sites (e.g. openai.com) where requests + BeautifulSoup only see empty HTML.
    Returns title + body text, truncated to max_chars.
    """
    html = _playwright_fetch_html(url)
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string if soup.title else "No title found"
    if soup.body:
        for tag in soup.body(["script", "style", "img", "input"]):
            tag.decompose()
        text = soup.body.get_text(separator="\n", strip=True)
    else:
        text = ""
    return (title + "\n\n" + text)[:max_chars]


def fetch_website_links_playwright(url):
    """Same as fetch_website_links but uses Playwright so JS-rendered links are included."""
    html = _playwright_fetch_html(url)
    soup = BeautifulSoup(html, "html.parser")
    links = [a.get("href") for a in soup.find_all("a")]
    return [link for link in links if link]


def fetch_website_contents(url):
    """
    Return the title and contents of the website at the given url;
    truncate to 2,000 characters as a sensible limit
    """
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.content, "html.parser")
    title = soup.title.string if soup.title else "No title found"
    if soup.body:
        for irrelevant in soup.body(["script", "style", "img", "input"]):
            irrelevant.decompose()
        text = soup.body.get_text(separator="\n", strip=True)
    else:
        text = ""
    return (title + "\n\n" + text)[:2_000]


def fetch_website_links(url):
    """
    Return the links on the webiste at the given url
    I realize this is inefficient as we're parsing twice! This is to keep the code in the lab simple.
    Feel free to use a class and optimize it!
    """
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.content, "html.parser")
    links = [link.get("href") for link in soup.find_all("a")]
    return [link for link in links if link]
