"""Configuration for search criteria and filters."""

from dataclasses import dataclass
from typing import Optional, List


@dataclass
class SearchCriteria:
    """Criteria for filtering auction listings."""

    # Price filters
    min_price: Optional[float] = None
    max_price: Optional[float] = None

    # Keyword filters
    required_keywords: List[str] = None
    excluded_keywords: List[str] = None

    # Condition filters
    acceptable_conditions: List[str] = None  # e.g., ["New", "Used", "For parts or not working"]

    # Shipping filters
    free_shipping_only: bool = False

    # Other filters
    min_bids: Optional[int] = None

    def __post_init__(self):
        """Initialize mutable default values."""
        if self.required_keywords is None:
            self.required_keywords = []
        if self.excluded_keywords is None:
            self.excluded_keywords = []
        if self.acceptable_conditions is None:
            self.acceptable_conditions = []

    def matches(self, listing: dict) -> bool:
        """Check if a listing matches the criteria.

        Args:
            listing: Dictionary containing listing data

        Returns:
            True if listing matches all criteria, False otherwise
        """
        # Price filters
        if self.min_price is not None and listing.get('price', 0) < self.min_price:
            return False
        if self.max_price is not None and listing.get('price', float('inf')) > self.max_price:
            return False

        # Keyword filters
        title = listing.get('title', '').lower()
        if self.required_keywords:
            if not all(keyword.lower() in title for keyword in self.required_keywords):
                return False

        if self.excluded_keywords:
            if any(keyword.lower() in title for keyword in self.excluded_keywords):
                return False

        # Condition filters
        if self.acceptable_conditions:
            condition = listing.get('condition', '')
            if condition not in self.acceptable_conditions:
                return False

        # Shipping filters
        if self.free_shipping_only and not listing.get('free_shipping', False):
            return False

        # Bid filters
        if self.min_bids is not None:
            bids = listing.get('bids', 0)
            if bids < self.min_bids:
                return False

        return True


@dataclass
class ScraperConfig:
    """Configuration for the scraper behavior."""

    # Browser settings
    headless: bool = True
    slow_mo: int = 0  # Milliseconds to slow down Playwright operations

    # Scraping settings
    max_pages: int = 5  # Maximum number of pages to scrape
    page_delay: float = 1.0  # Delay between page loads in seconds

    # Deep scraping settings
    deep_scrape: bool = False  # Navigate into each listing for detailed info
    detail_page_delay: float = 1.0  # Delay before scraping detail page
    max_listings_to_detail: Optional[int] = None  # Limit number of detail pages to scrape

    # Output settings
    output_file: Optional[str] = "results.json"
    verbose: bool = True
