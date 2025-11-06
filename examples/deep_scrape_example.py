"""Example demonstrating deep scraping of eBay listings."""

import asyncio
from sax_scraper.config import SearchCriteria, ScraperConfig
from sax_scraper.main import scrape_and_analyze


async def main():
    """Run deep scraping example."""

    # eBay search URL for alto saxophones
    url = (
        "https://www.ebay.com/sch/i.html"
        "?_nkw=alto+saxophone"
        "&_sacat=0"
        "&LH_Sold=1"           # Sold items
        "&LH_Complete=1"       # Completed listings
        "&_udlo=400"           # Min price $400
        "&_udhi=9999"          # Max price $9999
    )

    # Define filtering criteria
    criteria = SearchCriteria(
        min_price=400,
        max_price=2000,
        required_keywords=["yamaha"],  # Only Yamaha saxophones
        excluded_keywords=["damaged", "broken", "parts", "repair"],
        # acceptable_conditions=["New", "Used"],
        free_shipping_only=False,
    )

    # Configure scraper with deep scraping enabled
    config = ScraperConfig(
        headless=True,  # Set to False to see the browser in action
        max_pages=2,    # Scrape first 2 pages of results
        page_delay=1.5,

        # Deep scraping settings
        deep_scrape=True,              # Enable detailed scraping
        detail_page_delay=1.0,         # Wait 1s between detail pages
        max_listings_to_detail=5,      # Only scrape details for first 5 listings

        output_file="deep_scrape_results.json",
        verbose=True,
    )

    print("=" * 70)
    print("DEEP SCRAPING EXAMPLE")
    print("=" * 70)
    print("\nThis example will:")
    print("1. Scrape basic info from search results (2 pages)")
    print("2. Filter results based on criteria")
    print("3. Navigate into first 5 matching listings")
    print("4. Extract detailed product information")
    print("5. Save results to deep_scrape_results.json")
    print("\n" + "=" * 70 + "\n")

    # Run the scraper
    await scrape_and_analyze(url, criteria, config)

    print("\n" + "=" * 70)
    print("COMPLETE!")
    print("=" * 70)
    print(f"\nCheck 'deep_scrape_results.json' for detailed listing information.")
    print("\nDeep scraped fields include:")
    print("  - Full description")
    print("  - Item specifics (Brand, Model, Type, etc.)")
    print("  - Seller info and feedback")
    print("  - Item location")
    print("  - Return policy")
    print("  - Image URLs")
    print("  - And more!")


if __name__ == "__main__":
    asyncio.run(main())
