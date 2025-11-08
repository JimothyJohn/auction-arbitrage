"""Reverb sold listings scraper using Playwright."""

import asyncio
import logging
import re
from typing import List, Optional
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from playwright.async_api import async_playwright, Page, Browser

from .scraper_utils import setup_fast_page

# Set up logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class ReverbScraper:
    """Scraper for Reverb sold listing listings."""

    def __init__(self, headless: bool = True, slow_mo: int = 0):
        """Initialize the scraper.

        Args:
            headless: Whether to run browser in headless mode
            slow_mo: Milliseconds to slow down Playwright operations
        """
        self.headless = headless
        self.slow_mo = slow_mo
        self.browser: Optional[Browser] = None
        logger.info(f"ReverbScraper initialized: headless={headless}, slow_mo={slow_mo}")

    async def __aenter__(self):
        """Context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        await self.close()

    async def close(self):
        """Close the browser."""
        if self.browser:
            logger.info("Closing browser")
            await self.browser.close()
            self.browser = None
            logger.debug("Browser closed successfully")

    async def preview_results_count(self, url: str) -> dict:
        """Preview search results without scraping - just count items.

        Args:
            url: Reverb search URL

        Returns:
            Dictionary with result count and preview info
        """
        logger.info(f"Previewing results count for URL: {url}")
        async with async_playwright() as p:
            self.browser = await p.chromium.launch(
                headless=self.headless, slow_mo=self.slow_mo
            )
            context = await self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            page = await context.new_page()

            # Apply performance optimizations
            await setup_fast_page(page)

            try:
                # Load the page
                logger.debug(f"Navigating to URL: {url}")
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                logger.debug("Page loaded, waiting 3 seconds for content")
                await asyncio.sleep(3)

                # Wait for results container
                try:
                    logger.debug("Waiting for listing cards to appear")
                    await page.wait_for_selector('.rc-listing-card', timeout=15000)
                    logger.debug("Listing cards found")
                except Exception as e:
                    logger.warning(f"No listing cards found: {e}")
                    return {
                        "success": False,
                        "total_results": 0,
                        "message": "No results container found - search may have no results",
                    }

                # Count actual listing cards on page
                listing_count = 0
                try:
                    items = await page.query_selector_all('.rc-listing-card')
                    listing_count = len(items)
                    logger.info(f"Found {listing_count} listing cards on page")
                except Exception as e:
                    logger.error(f"Error counting listing cards: {e}")

                # Try to get total count from pagination or results text
                result_count = listing_count  # Default to visible count
                result_text = f"{listing_count} listings"

                # Look for pagination info
                try:
                    pagination_elem = await page.query_selector('.pagination__info, [class*="pagination"]')
                    if pagination_elem:
                        text = await pagination_elem.inner_text()
                        result_text = text
                        # Try to extract total from text like "Showing 1-45 of 1,234"
                        match = re.search(r'of\s+([\d,]+)', text)
                        if match:
                            result_count = int(match.group(1).replace(',', ''))
                except Exception:
                    pass

                result = {
                    "success": True,
                    "total_results": result_count,
                    "listings_on_page": listing_count,
                    "result_text": result_text,
                    "message": f"Found {result_count} total results ({listing_count} on first page)",
                }
                logger.info(f"Preview successful: {result['message']}")
                return result

            except Exception as e:
                logger.error(f"Error previewing results: {e}", exc_info=True)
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
        logger.info(f"Starting scrape: url={url}, max_pages={max_pages}, deep_scrape={deep_scrape}, start_page={start_page}")
        """Scrape auction listings from Reverb.

        Args:
            url: Reverb search URL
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
            context = await self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            page = await context.new_page()

            # Apply performance optimizations
            await setup_fast_page(page)

            all_listings = []
            current_page = 1
            has_more = False

            try:
                # Navigate to start page if not page 1
                page_url = url
                if start_page > 1:
                    page_url = self._build_page_url(url, start_page)
                    current_page = start_page
                    logger.debug(f"Starting from page {start_page}: {page_url}")

                logger.debug(f"Navigating to: {page_url}")
                await page.goto(page_url, wait_until="domcontentloaded", timeout=60000)
                logger.debug(f"Page loaded, waiting {page_delay}s")
                await asyncio.sleep(page_delay)

                # Wait for the specific listings container to appear
                try:
                    await page.wait_for_selector('.rc-listing-card', timeout=15000)
                except Exception:
                    # If no results container, listings might still load
                    pass

                # Scrape pages
                pages_scraped = 0
                while pages_scraped < max_pages:
                    logger.info(f"Scraping page {current_page}...")
                    print(f"Scraping page {current_page}...")

                    # Extract listings from current page
                    listings = await self._extract_listings(page)
                    all_listings.extend(listings)

                    logger.info(f"Found {len(listings)} listings on page {current_page}")
                    print(f"Found {len(listings)} listings on page {current_page}")

                    pages_scraped += 1

                    # Check for next page
                    next_button = await page.query_selector('a.pagination__next:not(.disabled), a[rel="next"]')
                    if not next_button:
                        has_more = False
                        break

                    has_more = True

                    if pages_scraped >= max_pages:
                        break

                    # Navigate to next page
                    try:
                        await next_button.click()
                        await asyncio.sleep(page_delay)
                        current_page += 1
                    except Exception as e:
                        print(f"Error navigating to next page: {e}")
                        break

            except Exception as e:
                logger.error(f"Error during scraping: {e}", exc_info=True)
                print(f"Error during scraping: {e}")
                raise
            finally:
                await page.close()

            # Perform deep scraping if enabled
            if deep_scrape and all_listings:
                logger.info(f"Starting deep scrape of {len(all_listings)} listings")
                print(f"\nStarting deep scrape of listing details...")
                all_listings = await self._deep_scrape_listings(
                    all_listings, detail_page_delay, max_listings_to_detail
                )

            result = {
                "listings": all_listings,
                "last_page": current_page,
                "has_more": has_more,
            }
            logger.info(f"Scrape complete: {len(all_listings)} total listings, last_page={current_page}, has_more={has_more}")
            return result

    def _build_page_url(self, base_url: str, page_num: int) -> str:
        """Build URL for a specific page number.

        Args:
            base_url: The base search URL
            page_num: Page number (1-indexed)

        Returns:
            URL with page parameter
        """
        parsed = urlparse(base_url)
        params = parse_qs(parsed.query)
        params['page'] = [str(page_num)]
        new_query = urlencode(params, doseq=True)
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))

    async def _extract_listings(self, page: Page) -> List[dict]:
        """Extract listing data from the current page.

        Args:
            page: Playwright page object

        Returns:
            List of listing dictionaries
        """
        listings = []

        # Wait for listings to load
        try:
            logger.debug("Waiting for listing cards on page")
            await page.wait_for_selector('.rc-listing-card', timeout=15000)
        except Exception as e:
            logger.warning(f"No listings found on page: {e}")
            print("No listings found on page")
            return listings

        # Get all listing items
        items = await page.query_selector_all('.rc-listing-card')
        logger.debug(f"Found {len(items)} listing cards to extract")

        for idx, item in enumerate(items, 1):
            try:
                listing_data = await self._extract_listing_data(item)
                if listing_data:
                    listings.append(listing_data)
                    logger.debug(f"Successfully extracted listing {idx}/{len(items)}: {listing_data.get('title', 'No title')[:50]}")
            except Exception as e:
                logger.error(f"Error extracting listing {idx}/{len(items)}: {e}", exc_info=True)
                print(f"Error extracting listing: {e}")
                continue

        logger.info(f"Extracted {len(listings)} listings from page")
        return listings

    async def _extract_listing_data(self, item) -> Optional[dict]:
        """Extract data from a single listing element.

        Args:
            item: Playwright element handle for listing

        Returns:
            Dictionary with listing data or None if extraction fails
        """
        try:
            logger.debug("Extracting listing data")
            # Extract title (h2 element within the card)
            title_elem = await item.query_selector('h2, h3, h4')
            title = await title_elem.inner_text() if title_elem else None

            if not title:
                logger.debug("No title found, skipping listing")
                return None

            logger.debug(f"Title: {title[:50]}")

            # Extract link (look for a[href*="/item/"])
            link_elem = await item.query_selector('a[href*="/item/"]')
            link = await link_elem.get_attribute('href') if link_elem else None

            # Make link absolute
            if link and link.startswith('/'):
                link = f"https://reverb.com{link}"

            # Extract price from meta tag (more reliable)
            price = None
            price_meta = await item.query_selector('meta[itemprop="price"]')
            if price_meta:
                price_content = await price_meta.get_attribute('content')
                if price_content:
                    price = float(price_content)

            # Fallback: try to parse from visible text
            if price is None:
                price_text_elem = await item.query_selector('[class*="price"]')
                if price_text_elem:
                    price_text = await price_text_elem.inner_text()
                    price = self._parse_price(price_text)

            # Extract condition (look for "Used", "New", etc.)
            condition_text = await item.inner_text()
            condition = self._extract_condition(condition_text)

            # Check if sold
            is_sold = 'SOLD' in condition_text or 'sold' in condition_text.lower()

            # Extract shipping info if available
            shipping_text = ""
            free_shipping = False
            shipping_elem = await item.query_selector('[class*="shipping"]')
            if shipping_elem:
                shipping_text = await shipping_elem.inner_text()
                free_shipping = 'free' in shipping_text.lower()

            result = {
                'platform': 'Reverb',
                'title': title,
                'price': price,
                'link': link,
                'condition': condition,
                'shipping': shipping_text,
                'free_shipping': free_shipping,
                'is_sold': is_sold,
            }
            logger.debug(f"Successfully extracted listing: ${price} - {title[:30]}")
            return result

        except Exception as e:
            logger.error(f"Error parsing listing data: {e}", exc_info=True)
            print(f"Error parsing listing data: {e}")
            return None

    @staticmethod
    def _parse_price(price_text: Optional[str]) -> Optional[float]:
        """Parse price string to float.

        Args:
            price_text: Price text like "$1,234.56"

        Returns:
            Price as float or None if parsing fails
        """
        if not price_text:
            return None

        try:
            # Remove currency symbols, commas, and whitespace
            price_text = re.sub(r'[^\d.]', '', price_text)
            return float(price_text)
        except (ValueError, AttributeError):
            return None

    @staticmethod
    def _extract_condition(text: str) -> str:
        """Extract condition from listing text.

        Args:
            text: Full text from listing

        Returns:
            Condition string or "Unknown"
        """
        # Common Reverb conditions
        conditions = [
            'Brand New',
            'Mint',
            'Excellent',
            'Very Good',
            'Good',
            'Fair',
            'Poor',
            'Non-functioning',
            'Used',
            'New',
        ]

        text_lower = text.lower()
        for condition in conditions:
            if condition.lower() in text_lower:
                # Try to extract the full condition phrase (e.g., "Used – Excellent")
                pattern = rf'({"|".join(re.escape(c) for c in conditions)})\s*[–-]\s*({"|".join(re.escape(c) for c in conditions)})'
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    return match.group(0)
                return condition

        return "Unknown"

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
            logger.info(f"Limiting deep scrape to {max_listings_to_detail} listings")

        total = len(listings_to_process)
        logger.info(f"Deep scraping {total} listings")

        for idx, listing in enumerate(listings_to_process, 1):
            if not listing.get('link'):
                logger.warning(f"Listing {idx}/{total} has no link, skipping")
                continue

            try:
                logger.info(f"Scraping detail page {idx}/{total}: {listing['title'][:50]}...")
                print(f"Scraping detail page {idx}/{total}: {listing['title'][:50]}...")

                page = await self.browser.new_page()
                await setup_fast_page(page)
                logger.debug(f"Navigating to detail page: {listing['link']}")
                await page.goto(listing['link'], wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(detail_page_delay)

                # Extract detailed information
                details = await self._scrape_listing_detail(page)
                logger.debug(f"Extracted {len(details)} detail fields")

                # Merge detailed info into the listing
                listing.update(details)

                await page.close()

            except Exception as e:
                logger.error(f"Error scraping detail page {idx}/{total}: {e}", exc_info=True)
                print(f"Error scraping detail page: {e}")
                continue

        logger.info(f"Deep scrape complete: processed {total} listings")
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
            description_elem = await page.query_selector('.description, [class*="description"]')
            if description_elem:
                details['description'] = (await description_elem.inner_text()).strip()

            # Extract year if available
            year_elem = await page.query_selector('[class*="year"]')
            if year_elem:
                year_text = await year_elem.inner_text()
                year_match = re.search(r'\b(19|20)\d{2}\b', year_text)
                if year_match:
                    details['year'] = year_match.group(0)

            # Extract make/model/brand from structured data or page
            try:
                # Look for schema.org structured data
                brand_elem = await page.query_selector('[itemprop="brand"]')
                if brand_elem:
                    details['brand'] = (await brand_elem.inner_text()).strip()

                model_elem = await page.query_selector('[itemprop="model"]')
                if model_elem:
                    details['model'] = (await model_elem.inner_text()).strip()
            except Exception:
                pass

            # Extract seller information
            seller_elem = await page.query_selector('[class*="seller"] a, .seller-name')
            if seller_elem:
                details['seller'] = (await seller_elem.inner_text()).strip()

            # Extract seller rating
            rating_elem = await page.query_selector('[class*="rating"], .seller-rating')
            if rating_elem:
                rating_text = await rating_elem.inner_text()
                details['seller_rating'] = rating_text.strip()

            # Extract location
            location_elem = await page.query_selector('[class*="location"], .item-location')
            if location_elem:
                details['location'] = (await location_elem.inner_text()).strip()

            # Extract shipping info
            shipping_elem = await page.query_selector('[class*="shipping-info"]')
            if shipping_elem:
                details['shipping_info'] = (await shipping_elem.inner_text()).strip()

            # Extract images
            image_urls = []
            image_elems = await page.query_selector_all('.photo-gallery img, [class*="gallery"] img')
            for img in image_elems[:10]:  # Limit to first 10 images
                src = await img.get_attribute('src')
                if src and 'http' in src:
                    image_urls.append(src)

            if image_urls:
                details['image_urls'] = image_urls

            # Extract sold date if available
            sold_date_elem = await page.query_selector('[class*="sold-date"], .sold-date')
            if sold_date_elem:
                sold_date = await sold_date_elem.inner_text()
                details['sold_date'] = sold_date.strip()

        except Exception as e:
            print(f"Error extracting detail page data: {e}")

        return details
