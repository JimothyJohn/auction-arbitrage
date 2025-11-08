"""eBay auction scraper using Playwright."""

import asyncio
import re
from typing import List, Optional
from urllib.parse import urlparse, parse_qs

from playwright.async_api import async_playwright, Page, Browser

from .scraper_utils import setup_fast_page


class EbayScraper:
    """Scraper for eBay sold auction listings."""

    def __init__(self, headless: bool = True, slow_mo: int = 0):
        """Initialize the scraper.

        Args:
            headless: Whether to run browser in headless mode
            slow_mo: Milliseconds to slow down Playwright operations
        """
        self.headless = headless
        self.slow_mo = slow_mo
        self.browser: Optional[Browser] = None

    async def __aenter__(self):
        """Context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        await self.close()

    async def close(self):
        """Close the browser."""
        if self.browser:
            await self.browser.close()
            self.browser = None

    async def preview_results_count(self, url: str) -> dict:
        """Preview search results without scraping - just count items.

        Args:
            url: eBay search URL

        Returns:
            Dictionary with result count and preview info
        """
        async with async_playwright() as p:
            self.browser = await p.chromium.launch(
                headless=self.headless, slow_mo=self.slow_mo
            )
            page = await self.browser.new_page()

            # Apply performance optimizations
            await setup_fast_page(page)

            try:
                # Load the page
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)

                # Wait for results container
                try:
                    await page.wait_for_selector('ul.srp-results', timeout=15000)
                except Exception:
                    return {
                        "success": False,
                        "total_results": 0,
                        "message": "No results container found - search may have no results",
                    }

                # Get the result count from eBay's counter
                result_count = 0
                result_text = "Unknown"

                # Try to find the results count element
                count_selectors = [
                    'h1.srp-controls__count-heading',
                    '.srp-controls__count-heading',
                    'span.BOLD.EMPHASIS',
                ]

                for selector in count_selectors:
                    try:
                        count_elem = await page.query_selector(selector)
                        if count_elem:
                            text = await count_elem.inner_text()
                            result_text = text
                            # Extract number from text like "1,234 results"
                            import re
                            numbers = re.findall(r'[\d,]+', text)
                            if numbers:
                                result_count = int(numbers[0].replace(',', ''))
                            break
                    except Exception:
                        continue

                # Also count actual listing cards on page as backup
                listing_count = 0
                try:
                    items = await page.query_selector_all('li.s-card')
                    # Filter out ads/placeholders
                    listing_count = len(items)
                except Exception:
                    pass

                return {
                    "success": True,
                    "total_results": result_count,
                    "listings_on_page": listing_count,
                    "result_text": result_text,
                    "message": f"Found {result_count} total results ({listing_count} on first page)",
                }

            except Exception as e:
                return {
                    "success": False,
                    "total_results": 0,
                    "message": f"Error previewing results: {str(e)}",
                }
            finally:
                await page.close()
                await self.close()

    async def scrape_listings(
        self,
        url: str,
        max_pages: int = 5,
        page_delay: float = 1.0,
        deep_scrape: bool = False,
        detail_page_delay: float = 1.0,
        max_listings_to_detail: Optional[int] = None,
        start_page: int = 1,
    ) -> dict:
        """Scrape auction listings from eBay.

        Args:
            url: eBay search URL
            max_pages: Maximum number of pages to scrape
            page_delay: Delay between page loads in seconds
            deep_scrape: Whether to navigate into each listing for detailed info
            detail_page_delay: Delay before scraping detail page
            max_listings_to_detail: Limit number of detail pages to scrape
            start_page: Page number to start scraping from (1-indexed)

        Returns:
            Dictionary with listings and metadata
        """
        async with async_playwright() as p:
            self.browser = await p.chromium.launch(
                headless=self.headless, slow_mo=self.slow_mo
            )
            page = await self.browser.new_page()

            # Apply performance optimizations
            await setup_fast_page(page)

            all_listings = []
            current_page = 1
            has_more = False

            try:
                # Use domcontentloaded first (faster and more reliable than networkidle)
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)

                # Wait for the specific listings container to appear
                try:
                    await page.wait_for_selector('ul.srp-results', timeout=15000)
                except Exception:
                    # If no results container, listings might still load
                    pass

                await asyncio.sleep(page_delay)

                # Navigate to start page if not page 1
                while current_page < start_page:
                    next_button = await page.query_selector('a.pagination__next')
                    if not next_button:
                        break
                    await next_button.click()
                    await asyncio.sleep(page_delay)
                    current_page += 1

                # Scrape pages
                pages_scraped = 0
                while pages_scraped < max_pages:
                    print(f"Scraping page {current_page}...")

                    # Extract listings from current page
                    listings = await self._extract_listings(page)
                    all_listings.extend(listings)

                    print(f"Found {len(listings)} listings on page {current_page}")

                    pages_scraped += 1

                    # Check for next page
                    next_button = await page.query_selector('a.pagination__next')
                    if not next_button:
                        has_more = False
                        break

                    has_more = True

                    if pages_scraped >= max_pages:
                        break

                    # Navigate to next page
                    await next_button.click()
                    await asyncio.sleep(page_delay)
                    current_page += 1

            except Exception as e:
                print(f"Error during scraping: {e}")
                raise
            finally:
                await page.close()

            # Perform deep scraping if enabled
            if deep_scrape and all_listings:
                print(f"\nStarting deep scrape of listing details...")
                all_listings = await self._deep_scrape_listings(
                    all_listings, detail_page_delay, max_listings_to_detail
                )

            return {
                "listings": all_listings,
                "last_page": current_page,
                "has_more": has_more,
            }

    async def _extract_listings(self, page: Page) -> List[dict]:
        """Extract listing data from the current page.

        Args:
            page: Playwright page object

        Returns:
            List of listing dictionaries
        """
        listings = []

        # Wait for listings to load (modern eBay uses .s-card)
        try:
            await page.wait_for_selector('li.s-card', timeout=15000)
        except Exception:
            print("No listings found on page")
            return listings

        # Check if there's a "Results matching fewer words" section
        # This indicates eBay is showing similar items that don't match the exact search
        fewer_words_section = None
        try:
            # Look for the heading that indicates similar/expanded results
            fewer_words_section = await page.query_selector('text=/Results matching fewer words/i')
            if fewer_words_section:
                print("⚠️ Found 'Results matching fewer words' section - filtering out similar items")
        except Exception:
            pass

        # Get all listing items
        items = await page.query_selector_all('li.s-card')

        for item in items:
            try:
                # If we found the "fewer words" section, check if this listing comes after it
                if fewer_words_section:
                    # Get the position of both elements
                    fewer_words_box = await fewer_words_section.bounding_box()
                    item_box = await item.bounding_box()

                    # If the listing appears below the "fewer words" section, skip it
                    if item_box and fewer_words_box and item_box['y'] > fewer_words_box['y']:
                        print(f"⏭️ Skipping listing after 'fewer words' section")
                        continue

                listing_data = await self._extract_listing_data(item)
                if listing_data:
                    listings.append(listing_data)
            except Exception as e:
                print(f"Error extracting listing: {e}")
                continue

        return listings

    async def _extract_listing_data(self, item) -> Optional[dict]:
        """Extract data from a single listing element.

        Args:
            item: Playwright element handle for listing

        Returns:
            Dictionary with listing data or None if extraction fails
        """
        try:
            # Extract title (modern eBay structure)
            title_elem = await item.query_selector('.s-card__title .su-styled-text')
            title = await title_elem.inner_text() if title_elem else None

            # Skip if it's a placeholder or ad
            if not title or title.lower() in ['shop on ebay', 'featured']:
                return None

            # Extract price
            price_elem = await item.query_selector('.s-card__price')
            price_text = await price_elem.inner_text() if price_elem else None
            price = self._parse_price(price_text)

            # Extract link
            link_elem = await item.query_selector('a.s-card__link')
            link = await link_elem.get_attribute('href') if link_elem else None

            # Extract condition
            condition_elem = await item.query_selector('.s-card__subtitle .su-styled-text')
            condition = await condition_elem.inner_text() if condition_elem else "Unknown"

            # Extract shipping info
            shipping_elem = await item.query_selector('.s-card__shipping')
            shipping_text = await shipping_elem.inner_text() if shipping_elem else ""
            free_shipping = 'free' in shipping_text.lower()

            # Extract bids (if available)
            bids_elem = await item.query_selector('.s-card__bids')
            bids_text = await bids_elem.inner_text() if bids_elem else "0"
            bids = self._parse_bids(bids_text)

            # Extract sold date (if available)
            sold_date_elem = await item.query_selector('.s-card__ended-date')
            sold_date = await sold_date_elem.inner_text() if sold_date_elem else None

            return {
                'platform': 'eBay',
                'title': title,
                'price': price,
                'link': link,
                'condition': condition,
                'shipping': shipping_text,
                'free_shipping': free_shipping,
                'bids': bids,
                'sold_date': sold_date,
            }

        except Exception as e:
            print(f"Error parsing listing data: {e}")
            return None

    @staticmethod
    def _parse_price(price_text: Optional[str]) -> Optional[float]:
        """Parse price string to float.

        Args:
            price_text: Price text like "$1,234.56" or "$1,234.56 to $2,000.00"

        Returns:
            Price as float or None if parsing fails
        """
        if not price_text:
            return None

        try:
            # Remove currency symbols and commas
            # Handle range prices by taking the first value
            price_text = price_text.split('to')[0].strip()
            price_text = re.sub(r'[^\d.]', '', price_text)
            return float(price_text)
        except (ValueError, AttributeError):
            return None

    @staticmethod
    def _parse_bids(bids_text: str) -> int:
        """Parse bids text to integer.

        Args:
            bids_text: Bids text like "5 bids" or "0"

        Returns:
            Number of bids as integer
        """
        try:
            return int(re.search(r'\d+', bids_text).group())
        except (ValueError, AttributeError):
            return 0

    async def _deep_scrape_listings(
        self,
        listings: List[dict],
        detail_page_delay: float,
        max_listings_to_detail: Optional[int],
    ) -> List[dict]:
        """Scrape detailed information from individual listing pages.

        Args:
            listings: List of basic listing data
            detail_page_delay: Delay before scraping detail page
            max_listings_to_detail: Maximum number of detail pages to scrape

        Returns:
            Updated listings with detailed information
        """
        listings_to_process = listings
        if max_listings_to_detail:
            listings_to_process = listings[:max_listings_to_detail]

        total = len(listings_to_process)

        for idx, listing in enumerate(listings_to_process, 1):
            if not listing.get('link'):
                continue

            try:
                print(f"Scraping detail page {idx}/{total}: {listing['title'][:50]}...")

                page = await self.browser.new_page()
                await setup_fast_page(page)
                await page.goto(listing['link'], wait_until="domcontentloaded", timeout=60000)

                # Wait for main content to load
                try:
                    await page.wait_for_selector('.vim', timeout=10000)
                except Exception:
                    pass

                await asyncio.sleep(detail_page_delay)

                # Extract detailed information
                details = await self._scrape_listing_detail(page)

                # Merge detailed info into the listing
                listing.update(details)

                await page.close()

            except Exception as e:
                print(f"Error scraping detail page: {e}")
                continue

        return listings

    async def _scrape_listing_detail(self, page: Page) -> dict:
        """Extract detailed information from a listing page.

        Args:
            page: Playwright page object on a listing detail page

        Returns:
            Dictionary with detailed listing information
        """
        details = {}

        try:
            # Extract full description
            description_elem = await page.query_selector('.vim.d-item-description iframe')
            if description_elem:
                # Switch to description iframe
                frame = await description_elem.content_frame()
                if frame:
                    description_text = await frame.inner_text('body')
                    details['description'] = description_text.strip()
            else:
                # Try alternative description selector
                alt_desc = await page.query_selector('.vim.d-item-description')
                if alt_desc:
                    details['description'] = (await alt_desc.inner_text()).strip()

            # Extract item specifics
            item_specifics = {}
            specific_rows = await page.query_selector_all('.ux-labels-values__labels-content')

            for row in specific_rows:
                try:
                    label_elem = await row.query_selector('.ux-labels-values__labels')
                    value_elem = await row.query_selector('.ux-labels-values__values')

                    if label_elem and value_elem:
                        label = (await label_elem.inner_text()).strip().rstrip(':')
                        value = (await value_elem.inner_text()).strip()
                        item_specifics[label] = value
                except Exception:
                    continue

            details['item_specifics'] = item_specifics

            # Extract brand and model from item specifics
            if 'Brand' in item_specifics:
                details['brand'] = item_specifics['Brand']
            if 'Model' in item_specifics:
                details['model'] = item_specifics['Model']
            if 'Type' in item_specifics:
                details['type'] = item_specifics['Type']
            if 'MPN' in item_specifics:
                details['mpn'] = item_specifics['MPN']

            # Extract seller information
            seller_elem = await page.query_selector('.ux-seller-section__item--seller a')
            if seller_elem:
                details['seller'] = (await seller_elem.inner_text()).strip()

            # Extract seller feedback score and rating with improved parsing
            # Try multiple selectors for feedback link
            feedback_link = await page.query_selector('a[href*="/fdbk/feedback_profile"], .ux-seller-section__item--seller a')
            if feedback_link:
                feedback_text = await feedback_link.inner_text()
                details['seller_feedback_raw'] = feedback_text.strip()

                # Parse feedback count (e.g., "1,234" or "5432")
                feedback_match = re.search(r'([\d,]+)', feedback_text)
                if feedback_match:
                    feedback_count = int(feedback_match.group(1).replace(',', ''))
                    details['seller_feedback_count'] = feedback_count

            # Try to find positive rating percentage
            # Look for patterns like "99.2% positive" or "100% positive"
            rating_selectors = [
                '.ux-seller-section__item--seller .ux-textspans--SECONDARY',
                '.ux-seller-section__item--seller span',
                '[class*="positive"]'
            ]

            for selector in rating_selectors:
                rating_elem = await page.query_selector(selector)
                if rating_elem:
                    rating_text = await rating_elem.inner_text()
                    # Extract percentage (e.g., "99.2%" or "100%")
                    percent_match = re.search(r'(\d+(?:\.\d+)?)\s*%', rating_text)
                    if percent_match:
                        details['seller_positive_rating'] = float(percent_match.group(1))
                        details['seller_rating_text'] = rating_text.strip()
                        break

            # Also try to extract from anywhere in seller section if not found
            if 'seller_positive_rating' not in details:
                seller_section = await page.query_selector('.ux-seller-section')
                if seller_section:
                    seller_text = await seller_section.inner_text()
                    # Look for percentage in the entire seller section
                    percent_match = re.search(r'(\d+(?:\.\d+)?)\s*%\s*positive', seller_text, re.IGNORECASE)
                    if percent_match:
                        details['seller_positive_rating'] = float(percent_match.group(1))

                    # Look for feedback count
                    if 'seller_feedback_count' not in details:
                        feedback_match = re.search(r'(\d{1,3}(?:,\d{3})*)\s*(?:feedback|ratings?)', seller_text, re.IGNORECASE)
                        if feedback_match:
                            details['seller_feedback_count'] = int(feedback_match.group(1).replace(',', ''))

            # Extract item location
            location_elem = await page.query_selector('[data-testid="ux-location-section"] .ux-textspans')
            if location_elem:
                details['item_location'] = (await location_elem.inner_text()).strip()

            # Extract return policy
            return_elem = await page.query_selector('.ux-return-simplified__subtitle')
            if return_elem:
                details['return_policy'] = (await return_elem.inner_text()).strip()

            # Extract image URLs
            image_urls = []
            image_elems = await page.query_selector_all('.ux-image-carousel-item img')
            for img in image_elems[:10]:  # Limit to first 10 images
                src = await img.get_attribute('src')
                if src and 'http' in src:
                    image_urls.append(src)

            if image_urls:
                details['image_urls'] = image_urls

            # Extract quantity sold (if available)
            quantity_elem = await page.query_selector('.ux-quantity-sold')
            if quantity_elem:
                quantity_text = await quantity_elem.inner_text()
                match = re.search(r'(\d+)\s*sold', quantity_text)
                if match:
                    details['quantity_sold'] = int(match.group(1))

            # Extract item number
            item_number_elem = await page.query_selector('[data-testid="ux-item-number"]')
            if item_number_elem:
                item_number_text = await item_number_elem.inner_text()
                match = re.search(r'(\d+)', item_number_text)
                if match:
                    details['item_number'] = match.group(1)

        except Exception as e:
            print(f"Error extracting detail page data: {e}")

        return details
