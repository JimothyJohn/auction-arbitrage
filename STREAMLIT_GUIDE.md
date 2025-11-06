# Streamlit Web Interface Guide

## Getting Started

Launch the web interface:

```bash
streamlit run app.py
```

Your default browser will open automatically to `http://localhost:8501`

## Interface Overview

### Sidebar - Configuration Panel

The left sidebar contains all your scraping configuration options:

#### 1. Search Parameters

**Search Keywords**
- Enter what you're looking for (e.g., "alto saxophone", "yamaha flute")
- The scraper will search eBay for these terms

**Category**
- Select a specific eBay category to narrow your search
- Options include:
  - All Categories (default)
  - Musical Instruments
  - Woodwind
  - Brass
  - Guitars & Basses
- Or leave as "All Categories" for broad searches

#### 2. Price Range

Set minimum and maximum price limits:
- **Min Price**: Listings below this price will be excluded
- **Max Price**: Listings above this price will be excluded
- Set to 0 to disable price filtering on either end

#### 3. Listing Status

Control what type of listings to include:
- **Sold Items Only**: Only show items that actually sold (recommended)
- **Completed Listings**: Include listings that ended (with or without sale)
- **US Sellers Only**: Filter to only US-based sellers

#### 4. Item Condition

Select which conditions are acceptable:
- New
- Open box
- Used
- For parts or not working

Leave empty to accept all conditions.

#### 5. Keyword Filters

**Required Keywords**
- Comma-separated list of keywords that MUST appear in the title
- Example: "professional,silver" - only shows listings with both words

**Excluded Keywords**
- Comma-separated list of keywords to exclude
- Example: "damaged,broken,parts" - excludes any listing with these words
- Default includes common damage-related terms

#### 6. Shipping Preferences

**Free Shipping Only**
- Check this to only show listings with free shipping

**Minimum Bids**
- Set a minimum number of bids required
- 0 = any number of bids (including Buy It Now)

#### 7. Scraper Settings

**Max Pages to Scrape**
- Each page contains ~50 listings
- More pages = more data but slower
- Recommended: 3-5 pages for testing

**Enable Deep Scraping**
- When checked, the scraper visits each listing page individually
- Extracts detailed info: full description, brand, model, seller info, images, etc.
- Significantly slower but much more detailed

**Max Listings to Deep Scrape**
- Limits how many individual pages to visit
- Only appears when Deep Scraping is enabled
- Recommended: 10-20 for testing

**Headless Mode**
- When checked, browser runs in background (faster)
- Uncheck to watch the browser scrape in real-time (useful for debugging)

### Main Panel

#### Generated eBay URL

Shows the exact URL that will be scraped based on your settings.
You can copy this URL to search on eBay manually if you want.

#### Actions

**🚀 Start Scraping Button**
- Click to begin scraping with your current settings
- Button disables during scraping to prevent duplicate runs
- Progress bar shows scraping status

### Results Display

After scraping completes, results appear below:

#### Summary Metrics (Top Row)

Five key statistics:
1. **Total Scraped**: Total listings found
2. **Matching Criteria**: How many passed your filters
3. **Average Price**: Mean price of matching listings
4. **Median Price**: Middle price value
5. **Price Range**: Difference between highest and lowest

#### Statistics Section

**Price Breakdown**
- Minimum price found
- Maximum price found
- Number with free shipping

**Conditions**
- Count of each condition type found

#### Matching Listings Table

Interactive table showing all matching listings:
- **Title**: Item title
- **Price**: Formatted price
- **Condition**: Item condition
- **Bids**: Number of bids
- **Free Shipping**: ✓ or ✗
- **Brand**: (if deep scraped)
- **Model**: (if deep scraped)
- **Seller**: (if deep scraped)
- **View on eBay**: Clickable link to the listing

You can:
- Sort by clicking column headers
- Scroll through all results
- Click links to open listings in new tab

#### Download Results

Two download options:

**Download JSON**
- Complete data including analysis and all listing fields
- Filename includes timestamp
- Best for re-importing or further processing

**Download CSV**
- Tabular format for Excel/Google Sheets
- Easier for manual analysis
- Filename includes timestamp

## Example Workflow

### Finding Good Deals on Alto Saxophones

1. **Set Search Parameters**
   - Keywords: "alto saxophone"
   - Category: "Woodwind"

2. **Set Price Range**
   - Min: $400
   - Max: $1500

3. **Configure Filters**
   - Conditions: "New", "Used"
   - Required Keywords: "yamaha" or "selmer"
   - Excluded: "damaged,repair,parts"

4. **Scraper Settings**
   - Max Pages: 3
   - Deep Scraping: ✓ Enabled
   - Max Deep Scrape: 15

5. **Start Scraping**
   - Click 🚀 Start Scraping
   - Wait 2-5 minutes for completion

6. **Review Results**
   - Check average/median prices
   - Sort table by price
   - Click links to view promising listings

7. **Export Data**
   - Download CSV for spreadsheet analysis
   - Or JSON for archiving

## Tips & Best Practices

### For Speed
- Keep max pages low (2-3)
- Disable deep scraping or limit to 5-10 listings
- Use headless mode

### For Detail
- Enable deep scraping
- Set higher max listings to detail (20-30)
- May take 5-10 minutes depending on settings

### For Accuracy
- Use specific keywords
- Set realistic price ranges
- Exclude damaged/repair items
- Enable "Sold Items Only"

### Common Issues

**No results found**
- Loosen your filters (fewer required keywords)
- Increase price range
- Remove condition restrictions

**Scraping is slow**
- Reduce max pages
- Disable deep scraping
- Lower max listings to detail

**Browser window appears**
- Headless mode is unchecked
- Check the "Headless Mode" option for background operation

**Error during scraping**
- Check internet connection
- Playwright may need reinstall: `playwright install chromium`
- Try reducing max pages

## Advanced Usage

### Saving Configurations

Your settings persist within the browser session. To save configurations permanently:

1. Document your settings manually
2. Or modify `sax_scraper/main.py` with your preferred defaults

### Running Multiple Searches

The interface supports sequential searches:
1. Complete one search
2. Modify settings
3. Click Start Scraping again
4. Download each result set separately

### Combining with Python API

Results from the web interface can be used as a reference for building Python scripts.
Use the "Generated eBay URL" as a starting point for programmatic scraping.

## Keyboard Shortcuts

Standard Streamlit shortcuts:
- `R` - Rerun the app
- `C` - Clear cache
- `Ctrl+C` in terminal - Stop the server

## Need Help?

- Check the main README.md for installation issues
- Review example scripts in `examples/` directory
- Open an issue on GitHub for bugs or feature requests
