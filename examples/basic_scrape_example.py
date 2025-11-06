"""Basic example of scraping eBay listings without deep scraping."""

import asyncio
from sax_scraper.config import SearchCriteria, ScraperConfig
from sax_scraper.main import scrape_and_analyze


async def main():
    """Run basic scraping example."""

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
        required_keywords=["alto", "saxophone"],
        excluded_keywords=["damaged", "broken"],
    )

    # Configure scraper - basic mode (no deep scraping)
    config = ScraperConfig(
        headless=True,
        max_pages=3,
        page_delay=1.5,
        deep_scrape=False,  # Disabled - only scrape search results
        output_file="basic_results.json",
        verbose=True,
    )

    print("=" * 70)
    print("BASIC SCRAPING EXAMPLE")
    print("=" * 70)
    print("\nThis example will scrape basic info from search results only.")
    print("For detailed product info, see deep_scrape_example.py")
    print("\n" + "=" * 70 + "\n")

    # Run the scraper
    await scrape_and_analyze(url, criteria, config)

    print("\n" + "=" * 70)
    print("COMPLETE!")
    print("=" * 70)
    print(f"\nResults saved to 'basic_results.json'")


if __name__ == "__main__":
    asyncio.run(main())
