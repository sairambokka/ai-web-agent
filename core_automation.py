"""
Core Playwright Automation Script
Demonstrates: Web scraping, search automation, and error handling
Task: Search for a product on Amazon and return its price

This module can be used as:
1. Standalone script: python core_automation.py "product name"
2. Reusable class: from core_automation import PlaywrightAutomation
"""

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright, Browser, Page, TimeoutError as AsyncPlaywrightTimeoutError
from typing import Optional
import sys


class PlaywrightAutomation:
    """Reusable Playwright automation class with common browser operations"""

    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None

    async def start(self, headless: bool = False):
        """Start Playwright browser (async)"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=headless)
        self.page = await self.browser.new_page()
        self.page.set_default_timeout(30000)

    async def navigate(self, url: str) -> str:
        """Navigate to a URL"""
        try:
            await self.page.goto(url, wait_until="domcontentloaded")
            return f"Successfully navigated to {url}"
        except Exception as e:
            return f"Error navigating to {url}: {str(e)}"

    async def click_element(self, selector: str, timeout: int = 5000) -> str:
        """Click an element by CSS selector"""
        try:
            await self.page.locator(selector).first.click(timeout=timeout)
            return f"Successfully clicked: {selector}"
        except Exception as e:
            return f"Error clicking {selector}: {str(e)}"

    async def fill_input(self, selector: str, text: str, timeout: int = 5000) -> str:
        """Fill an input field"""
        try:
            await self.page.locator(selector).first.fill(text, timeout=timeout)
            return f"Successfully filled {selector} with: {text}"
        except Exception as e:
            return f"Error filling {selector}: {str(e)}"

    async def extract_text(self, selector: str, limit: int = 10) -> str:
        """Extract text from element(s)"""
        try:
            elements = await self.page.locator(selector).all()
            texts = []
            for elem in elements[:limit]:
                text = await elem.inner_text()
                if text.strip():
                    texts.append(text.strip())
            return "\n".join(texts) if texts else "No text found"
        except Exception as e:
            return f"Error extracting text: {str(e)}"

    async def get_current_url(self) -> str:
        """Get current page URL"""
        return self.page.url

    async def wait_for_element(self, selector: str, timeout: int = 10000) -> str:
        """Wait for an element to be visible"""
        try:
            await self.page.locator(selector).first.wait_for(state="visible", timeout=timeout)
            return f"Element {selector} is visible"
        except Exception as e:
            return f"Error waiting for {selector}: {str(e)}"

    async def handle_cookie_consent(self, selectors: list[str] = None) -> str:
        """Handle common cookie consent dialogs"""
        if selectors is None:
            selectors = ["#sp-cc-accept", "#a-autoid-0-announce", "button[id*='accept']"]

        for selector in selectors:
            try:
                button = self.page.locator(selector)
                if await button.is_visible(timeout=2000):
                    await button.click()
                    return f"Accepted cookie consent: {selector}"
            except:
                continue
        return "No cookie consent found"

    async def cleanup(self):
        """Close browser and cleanup resources"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()


def search_product_price(product_name: str, max_retries: int = 3) -> dict:
    """
    Search for a product on Amazon and retrieve its price.

    Args:
        product_name: The product to search for
        max_retries: Maximum number of retry attempts for failed operations

    Returns:
        dict with 'success', 'product', 'price', and 'message' keys
    """
    result = {
        'success': False,
        'product': product_name,
        'price': None,
        'message': ''
    }

    with sync_playwright() as p:
        browser = None
        try:
            # Launch browser
            print(f"[INFO] Launching browser...")
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()

            # Set timeout for all operations
            page.set_default_timeout(30000)  # 30 seconds

            # Navigate to Amazon
            print(f"[INFO] Navigating to Amazon...")
            page.goto("https://www.amazon.com", wait_until="domcontentloaded")

            # Handle cookie consent if present (common blocker)
            try:
                cookie_button = page.locator("#sp-cc-accept, #a-autoid-0-announce")
                if cookie_button.is_visible(timeout=2000):
                    cookie_button.click()
                    print("[INFO] Accepted cookie consent")
            except:
                pass  # No cookie banner, continue

            # Find and fill search box
            print(f"[INFO] Searching for '{product_name}'...")
            search_box = page.locator("#twotabsearchtextbox")

            # Wait for search box to be visible and enabled
            search_box.wait_for(state="visible", timeout=10000)
            search_box.fill(product_name)

            # Click search button
            search_button = page.locator("#nav-search-submit-button")
            search_button.click()

            # Wait for results to load
            print(f"[INFO] Waiting for search results...")
            page.wait_for_load_state("domcontentloaded")

            # Try to find the first product price with retry logic
            price = None
            for attempt in range(max_retries):
                try:
                    # Look for price in common Amazon price selectors
                    price_selectors = [
                        ".a-price-whole",
                        "span.a-price span.a-offscreen",
                        ".a-price .a-offscreen"
                    ]

                    for selector in price_selectors:
                        price_element = page.locator(selector).first
                        if price_element.is_visible(timeout=3000):
                            price_text = price_element.inner_text()
                            # Clean up price text
                            price = price_text.strip().replace('\n', '.')
                            if price:
                                break

                    if price:
                        break

                except PlaywrightTimeoutError:
                    if attempt < max_retries - 1:
                        print(f"[WARN] Attempt {attempt + 1} failed, retrying...")
                        page.wait_for_timeout(1000)
                    continue

            if not price:
                raise Exception("No price found on search results page")

            # Get product title for confirmation
            try:
                title_element = page.locator("h2.a-size-mini span").first
                product_title = title_element.inner_text(timeout=5000)
            except:
                product_title = "Product found (title unavailable)"

            result['success'] = True
            result['price'] = price
            result['message'] = f"Success! Found '{product_title}' with price: ${price}"

        except PlaywrightTimeoutError as e:
            result['message'] = f"Error: Timeout while loading page or waiting for elements - {str(e)}"
            print(f"[ERROR] {result['message']}")

        except Exception as e:
            result['message'] = f"Error: {str(e)}"
            print(f"[ERROR] {result['message']}")

        finally:
            # Always cleanup browser
            if browser:
                browser.close()
                print("[INFO] Browser closed")

    return result


def main():
    """Main entry point for the script"""
    # Default product to search
    product = "Instant Pot 4qt Air Fryer"

    # Allow command line argument
    if len(sys.argv) > 1:
        product = " ".join(sys.argv[1:])

    print("=" * 60)
    print("Amazon Product Price Finder")
    print("=" * 60)
    print(f"Searching for: {product}\n")

    # Execute the search
    result = search_product_price(product)

    # Print final result
    print("\n" + "=" * 60)
    if result['success']:
        print(f"✓ {result['message']}")
    else:
        print(f"✗ {result['message']}")
    print("=" * 60)

    # Exit with appropriate code
    sys.exit(0 if result['success'] else 1)


if __name__ == "__main__":
    main()
