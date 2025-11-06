"""Main entry point for the eBay auction scraper."""

import asyncio
import sys
from typing import Optional

from .scraper import EbayScraper
from .analyzer import ListingAnalyzer
from .config import SearchCriteria, ScraperConfig


async def scrape_and_analyze(
    url: str,
    criteria: Optional[SearchCriteria] = None,
    config: Optional[ScraperConfig] = None,
) -> None:
    """Scrape eBay listings and analyze results.

    Args:
        url: eBay search URL
        criteria: Search criteria for filtering
        config: Scraper configuration
    """
    # Use defaults if not provided
    if criteria is None:
        criteria = SearchCriteria()
    if config is None:
        config = ScraperConfig()

    # Initialize scraper
    scraper = EbayScraper(headless=config.headless, slow_mo=config.slow_mo)

    try:
        # Scrape listings
        print(f"Starting scraper for URL: {url}")
        print(f"Max pages: {config.max_pages}")
        print("-" * 60)

        listings = await scraper.scrape_listings(
            url=url,
            max_pages=config.max_pages,
            page_delay=config.page_delay,
            deep_scrape=config.deep_scrape,
            detail_page_delay=config.detail_page_delay,
            max_listings_to_detail=config.max_listings_to_detail,
        )

        print(f"\nTotal listings scraped: {len(listings)}")

        # Filter and analyze
        analyzer = ListingAnalyzer(criteria)
        filtered_listings = analyzer.filter_listings(listings)

        print(f"Listings matching criteria: {len(filtered_listings)}")

        # Generate analysis
        analysis = analyzer.analyze(filtered_listings)

        # Print summary
        if config.verbose:
            analyzer.print_summary(analysis)

        # Save results
        if config.output_file:
            analyzer.save_results(filtered_listings, analysis, config.output_file)

        # Print sample listings
        if filtered_listings and config.verbose:
            print("\nSample matching listings:")
            print("-" * 60)
            for i, listing in enumerate(filtered_listings[:5], 1):
                print(f"\n{i}. {listing['title']}")
                print(f"   Price: ${listing['price']:.2f}")
                print(f"   Condition: {listing['condition']}")
                if listing.get('brand'):
                    print(f"   Brand: {listing['brand']}")
                if listing.get('model'):
                    print(f"   Model: {listing['model']}")
                if listing.get('seller'):
                    print(f"   Seller: {listing['seller']}")
                if listing.get('item_location'):
                    print(f"   Location: {listing['item_location']}")
                print(f"   Link: {listing['link']}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        raise
    finally:
        await scraper.close()


def main():
    """Main entry point for CLI."""
    # Example usage with the provided URL
    url = "https://www.ebay.com/sch/i.html?_nkw=alto+saxophone&_sacat=0&_from=R40&_trksid=p2334524.m570.l1313&LH_TitleDesc=0&_udlo=400&rt=nc&_odkw=yamaha+alto+saxophone&_osacat=0&_sop=16&LH_PrefLoc=1&LH_Complete=1&_udhi=9999&LH_Sold=1"

    # Define search criteria
    criteria = SearchCriteria(
        min_price=400,
        max_price=9999,
        # Example filters - customize as needed
        required_keywords=["alto", "saxophone"],
        excluded_keywords=["damaged", "broken"],
        # acceptable_conditions=["New", "Used", "Open box"],
        free_shipping_only=False,
    )

    # Define scraper config
    config = ScraperConfig(
        headless=True,
        max_pages=3,  # Limit to 3 pages for testing
        page_delay=1.5,
        deep_scrape=True,  # Enable deep scraping of listing details
        detail_page_delay=1.0,  # Delay between detail page loads
        max_listings_to_detail=10,  # Limit detail scraping to first 10 listings
        output_file="results.json",
        verbose=True,
    )

    # Run the scraper
    asyncio.run(scrape_and_analyze(url, criteria, config))


if __name__ == "__main__":
    main()
