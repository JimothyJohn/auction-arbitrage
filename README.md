# Sax Scraper

A Python project that uses Playwright to scrape and analyze sold eBay auction listings based on custom criteria.

## TODO

[ ] Scrape results from Reverb as well: https://reverb.com/brand/selmer?product_type=band-and-orchestra&category=saxophones&show_only_sold=true&condition=used&item_region=US&price_min=200&price_max=9999

## Features

- **Streamlit web interface** for easy point-and-click scraping (no coding required!)
- Scrapes sold/completed eBay auction listings
- **Deep scraping mode** to extract detailed product information from individual listing pages
- Filters listings based on customizable criteria:
  - Price range
  - Required/excluded keywords
  - Item condition
  - Shipping options
  - Number of bids
- Generates statistical analysis of results
- Exports data to JSON and CSV formats with comprehensive listing details
- Headless browser support for automation
- Command-line interface for advanced users

## Installation

1. Clone the repository:
```bash
git clone <your-repo-url>
cd sax-scraper
```

2. Install dependencies using pip:
```bash
pip install -e .
```

3. Install Playwright browsers:
```bash
playwright install chromium
```

## Quick Start

The fastest way to start scraping is with the **Streamlit web interface**:

```bash
streamlit run app.py
```

This opens a web browser with an easy-to-use interface where you can:
1. Enter your search terms (e.g., "alto saxophone")
2. Set your filters (price, condition, keywords)
3. Click "Start Scraping"
4. View results and download as JSON or CSV

No coding required!

## Usage

### Basic Usage

Run the scraper with default settings:

```bash
python main.py
```

Or use the installed command:

```bash
sax-scraper
```

### Web Interface (Streamlit)

The easiest way to use the scraper is through the **Streamlit web interface**:

```bash
streamlit run app.py
```

This will open a web browser with an interactive interface where you can:

- **Search Configuration**: Enter keywords, select categories, set price ranges
- **Filters**: Choose conditions, shipping preferences, keyword filters
- **Scraper Settings**: Configure pages to scrape, enable/disable deep scraping
- **Live URL Preview**: See the generated eBay URL as you adjust settings
- **Results Display**: View statistics, charts, and a sortable table of listings
- **Export**: Download results as JSON or CSV

Perfect for non-technical users or quick testing!

📖 **See [STREAMLIT_GUIDE.md](STREAMLIT_GUIDE.md) for a detailed walkthrough of the web interface.**

### Examples

Check the `examples/` directory for complete usage examples:

- `basic_scrape_example.py` - Fast scraping of search results only
- `deep_scrape_example.py` - Detailed scraping with individual listing pages

Run an example:
```bash
python examples/deep_scrape_example.py
```

### Customizing Search Criteria

Edit `sax_scraper/main.py` to customize the search:

```python
from sax_scraper.config import SearchCriteria, ScraperConfig
from sax_scraper.main import scrape_and_analyze

# Define your eBay search URL
url = "https://www.ebay.com/sch/i.html?_nkw=alto+saxophone&LH_Sold=1&LH_Complete=1"

# Set up filtering criteria
criteria = SearchCriteria(
    min_price=400,
    max_price=2000,
    required_keywords=["yamaha", "professional"],
    excluded_keywords=["damaged", "broken", "parts"],
    acceptable_conditions=["New", "Used"],
    free_shipping_only=True,
    min_bids=5,
)

# Configure scraper behavior
config = ScraperConfig(
    headless=True,          # Run without visible browser
    max_pages=5,            # Scrape up to 5 pages
    page_delay=1.5,         # Wait 1.5s between pages
    deep_scrape=True,       # Enable detailed scraping of each listing
    detail_page_delay=1.0,  # Wait 1s before scraping detail page
    max_listings_to_detail=20,  # Limit deep scrape to first 20 listings
    output_file="results.json",
    verbose=True,
)

# Run the scraper
import asyncio
asyncio.run(scrape_and_analyze(url, criteria, config))
```

### Deep Scraping

By default, the scraper only collects basic information from the search results page. Enable **deep scraping** to navigate into each individual listing page and extract detailed product information:

```python
config = ScraperConfig(
    deep_scrape=True,              # Enable deep scraping
    detail_page_delay=1.0,         # Delay between detail page loads
    max_listings_to_detail=20,     # Limit to first 20 listings (optional)
)
```

**Deep scraping extracts:**
- Full item description
- Item specifics (Brand, Model, Type, MPN, etc.)
- Seller information and feedback score
- Item location
- Return policy
- Multiple image URLs
- Quantity sold
- Item number

**Important notes:**
- Deep scraping is significantly slower since it visits each listing page individually
- Use `max_listings_to_detail` to limit the number of pages scraped for faster testing
- Set `detail_page_delay` appropriately to avoid rate limiting
- The scraper will first collect all basic listings, then perform deep scraping on the filtered results

### Creating eBay Search URLs

To create a search URL:

1. Go to eBay.com
2. Search for your item (e.g., "alto saxophone")
3. Apply filters:
   - Check "Sold Items" and "Completed Items"
   - Set price range
   - Select preferred location
   - Add any other filters
4. Copy the URL from your browser

Example URL structure:
```
https://www.ebay.com/sch/i.html?
  _nkw=alto+saxophone          # Search keywords
  &LH_Sold=1                   # Sold items only
  &LH_Complete=1               # Completed listings
  &_udlo=400                   # Min price
  &_udhi=9999                  # Max price
  &LH_PrefLoc=1                # Preferred location (US)
  &_sop=16                     # Sort order
```

## Configuration Options

### SearchCriteria

| Parameter | Type | Description |
|-----------|------|-------------|
| `min_price` | float | Minimum acceptable price |
| `max_price` | float | Maximum acceptable price |
| `required_keywords` | List[str] | Keywords that must be in title |
| `excluded_keywords` | List[str] | Keywords to exclude from results |
| `acceptable_conditions` | List[str] | Acceptable item conditions |
| `free_shipping_only` | bool | Filter for free shipping only |
| `min_bids` | int | Minimum number of bids |

### ScraperConfig

| Parameter | Type | Description |
|-----------|------|-------------|
| `headless` | bool | Run browser in headless mode |
| `slow_mo` | int | Slow down operations (ms) |
| `max_pages` | int | Maximum pages to scrape |
| `page_delay` | float | Delay between pages (seconds) |
| `deep_scrape` | bool | Navigate into each listing for detailed info |
| `detail_page_delay` | float | Delay before scraping detail page (seconds) |
| `max_listings_to_detail` | int | Limit number of detail pages to scrape |
| `output_file` | str | Output JSON file path |
| `verbose` | bool | Print detailed output |

## Output

The scraper generates a JSON file with analysis and listing data.

**Note:** When `deep_scrape=True`, additional fields like `description`, `brand`, `model`, `seller`, `item_specifics`, `image_urls`, and more are included in each listing.

```json
{
  "analysis": {
    "total_listings": 150,
    "matching_listings": 42,
    "average_price": 876.50,
    "median_price": 850.00,
    "min_price": 425.00,
    "max_price": 1500.00,
    "price_range": 1075.00,
    "conditions": {
      "Used": 35,
      "New": 7
    },
    "free_shipping_count": 28
  },
  "listings": [
    {
      "title": "Yamaha YAS-62 Professional Alto Saxophone",
      "price": 899.99,
      "link": "https://www.ebay.com/itm/...",
      "condition": "Used",
      "shipping": "Free shipping",
      "free_shipping": true,
      "bids": 12,
      "sold_date": "Nov 4, 2025",
      "description": "Full item description text...",
      "brand": "Yamaha",
      "model": "YAS-62",
      "type": "Alto Saxophone",
      "seller": "seller_name",
      "seller_feedback": "99.8% positive",
      "item_location": "New York, NY",
      "return_policy": "30 days returns",
      "image_urls": ["https://...", "https://..."],
      "item_specifics": {
        "Brand": "Yamaha",
        "Model": "YAS-62",
        "Type": "Alto Saxophone",
        "Finish": "Lacquer"
      }
    }
  ]
}
```

## Project Structure

```
sax-scraper/
├── sax_scraper/
│   ├── __init__.py      # Package initialization
│   ├── config.py        # Configuration classes
│   ├── scraper.py       # Playwright scraping logic (with deep scraping)
│   ├── analyzer.py      # Filtering and analysis
│   └── main.py          # Main entry point
├── examples/
│   ├── basic_scrape_example.py   # Basic scraping example
│   └── deep_scrape_example.py    # Deep scraping example
├── .streamlit/
│   └── config.toml      # Streamlit configuration
├── app.py               # Streamlit web interface
├── main.py              # CLI wrapper
├── STREAMLIT_GUIDE.md   # Web interface user guide
├── pyproject.toml       # Project metadata
└── README.md            # This file
```

## Requirements

- Python >= 3.12
- playwright >= 1.40.0
- python-dotenv >= 1.0.0
- streamlit >= 1.28.0
- pandas >= 2.0.0

## Troubleshooting

### Playwright Installation Issues

If you encounter issues with Playwright, try:

```bash
playwright install --force chromium
```

### Scraping Fails

- Check that the eBay URL is valid and returns results
- Reduce `max_pages` if timing out
- Increase `page_delay` if being rate-limited
- Try with `headless=False` to see what's happening

### No Results Found

- Verify your search criteria aren't too restrictive
- Check that listings exist for your search on eBay
- Ensure the URL includes `LH_Sold=1` and `LH_Complete=1`

### Streamlit Issues

**Port already in use**
```bash
streamlit run app.py --server.port 8502
```

**App won't start**
- Ensure all dependencies are installed: `pip install -e .`
- Check Python version: `python --version` (should be 3.12+)

**Scraping hangs in Streamlit**
- Try disabling headless mode to see browser activity
- Reduce max pages or disable deep scraping
- Check terminal for error messages

## License

MIT

## Contributing

Pull requests are welcome! Please feel free to submit issues or improvements.
