# 💎 Auction Arbitrage

**Find profitable buying and selling opportunities for musical instruments by analyzing sold listings across eBay and Reverb.**

Auction Arbitrage helps you identify undervalued items, compare prices across platforms, and make data-driven decisions for flipping instruments for profit.

---

## 🎯 Why This Exists

The musical instrument market is fragmented across multiple platforms, making it difficult to:
- **Compare prices** across eBay and Reverb
- **Identify arbitrage opportunities** where items sell for different prices on different platforms
- **Track market trends** for specific instruments, brands, or models
- **Find undervalued listings** based on historical sold data

Auction Arbitrage solves this by:
- ✅ Scraping sold listings from both eBay and Reverb simultaneously
- ✅ Providing unified search with shared filters
- ✅ Analyzing price distributions with percentile metrics (bid, median, ask)
- ✅ Extracting seller reputation data for quality assessment
- ✅ Filtering out unwanted items with negative keyword matching
- ✅ Exporting combined data for further analysis

---

## 🚀 Quick Start

### Installation

1. **Clone the repository:**
```bash
git clone https://github.com/yourusername/sax-scraper.git
cd sax-scraper
```

2. **Install dependencies using uv (recommended):**
```bash
uv sync
```

Or using pip:
```bash
pip install -e .
```

3. **Install Playwright browsers:**
```bash
playwright install chromium
```

### Running the App

Start the Streamlit web interface:
```bash
uv run streamlit run app.py
```

Or if using pip:
```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`

---

## 📖 Usage Overview

### 1. Choose Your Platform
Select from the dropdown:
- **Both** - Scrape eBay and Reverb simultaneously (recommended)
- **eBay Only** - Search only eBay listings
- **Reverb Only** - Search only Reverb listings

### 2. Configure Search Parameters
**Search Keywords:** Enter what you're looking for (e.g., "saxophone", "Selmer Mark VI")

**Filters:**
- Price range (min/max)
- Item condition (New, Used, Refurbished, etc.)
- Sold items only
- US sellers only
- Exclude keywords (filter out "case", "mouthpiece", "stand", etc.)

**Sort Order (eBay):**
- Price + Shipping: Highest First
- Price + Shipping: Lowest First
- Best Match
- Newly Listed

**Results Per Page (eBay):** 60, 120, or 240 results per page

### 3. Scraping Settings
- **Max Pages:** Number of pages to scrape (more pages = more data)
- **Deep Scraping:** Extract detailed info from each listing page (seller ratings, descriptions, etc.)
- **Max Listings to Deep Scrape:** Limit deep scraping for faster results (recommended: 5-10)
- **Auto-save Results:** Automatically save to `scrape_results/` folder

### 4. View Results
After scraping, you'll see:
- **Price Metrics:** Total Listings, Median Price, Bid (10th percentile), Ask (90th percentile)
- **Price Distribution Histogram:** Visual breakdown of sold prices
- **Results Table:** Sortable listings with:
  - Platform (eBay or Reverb)
  - Title
  - Price
  - Condition
  - Seller info (if deep scrape enabled)
  - Link to listing

### 5. Export and Enhance Data
After scraping:
- **AI Enhancement**: Extract Make/Model/Year with one click
- **Download JSON**: Complete data with all fields
- **Download CSV**: Spreadsheet format for Excel/Google Sheets
- **Auto-save**: Optionally save to `scrape_results/` folder

---

## 💡 Use Cases

### 1. **Finding Arbitrage Opportunities**
Search for "Selmer Mark VI" on both platforms:
- Compare median prices: eBay $3,500 vs Reverb $4,200
- Look for eBay listings below $3,200 (10th percentile) to flip on Reverb
- Filter high-reputation sellers for quality assurance

### 2. **Market Research**
Before listing an item:
- Check recent sold prices across both platforms
- Analyze price distribution to set competitive pricing
- Review seller ratings to understand competition

### 3. **Deal Hunting**
Set up searches with exclusions:
- Search: "alto saxophone"
- Exclude: "mouthpiece, case, stand, reed, neck strap"
- Find actual instruments, not accessories
- Sort by lowest price to find deals

### 4. **Brand/Model Tracking**
Track specific instruments over time:
- Scrape "Yamaha YAS-62" weekly
- Export data to track price trends
- Identify seasonal patterns

---

## 🔧 Advanced Features

### Deep Scraping
Extracts additional data from individual listing pages:
- Full descriptions
- Seller feedback count and rating percentage
- Item specifics (Brand, Model, Year, etc.)
- Multiple images
- Location information

**Trade-off:** Much slower but provides critical data for quality assessment.

### Negative Keyword Filtering
Post-process results to filter out unwanted items:
- Exclude: "case, mouthpiece, stand"
- Filters are applied **after** scraping
- No need to re-scrape when adjusting filters
- Shows count of filtered listings

### AI Enhancement
Extract structured data from listing titles:
- Click **"🤖 Extract Make/Model/Year"** after scraping
- Listings processed in batches of 50
- AI extracts: Manufacturer, Model, Year
- Enhanced data appears in results table
- Requires GEMINI_API_KEY environment variable

---

## 📊 Understanding Price Metrics

- **Total Listings:** Number of sold items found
- **Median Price:** Middle value (50th percentile) - best representation of "typical" price
- **Bid Price:** 10th percentile - good for finding undervalued items
- **Ask Price:** 90th percentile - upper range for premium items

Use these metrics to:
- Set buy limits (around Bid price)
- Set sell targets (around Ask price)
- Assess if a listing is a good deal (below Median)

---

## 🛠️ Technical Details

### Built With
- **Streamlit** - Web interface
- **Playwright** - Headless browser automation
- **Pandas** - Data analysis
- **Plotly** - Interactive charts

### Data Collected

**Basic Scrape:**
- Title, Price, Condition, Link
- Platform identifier (eBay/Reverb)
- Shipping information

**Deep Scrape (additional):**
- Full description
- Seller username and feedback
- Item specifics and metadata
- Images and location
- Return policy

---

## 🐛 Troubleshooting

### Scraping Fails or Times Out
- Reduce `Max Pages` to 1-2 for testing
- Increase page delays in settings
- Disable deep scraping temporarily
- Check your internet connection

### No Results Found
- Verify search keywords are correct
- Check that "Sold Items Only" is enabled
- Try broader search terms
- Ensure eBay/Reverb has sold items for your search

### Playwright Issues
```bash
playwright install --force chromium
```

### Port Already in Use
```bash
uv run streamlit run app.py --server.port 8502
```

---

## 📁 Project Structure

```
sax-scraper/
├── sax_scraper/
│   ├── scraper.py           # eBay scraper
│   ├── reverb_scraper.py    # Reverb scraper
│   ├── llm_analyzer.py      # AI enhancement with Gemini
│   ├── analytics.py         # Price metrics
│   ├── ui_components.py     # Reusable UI components
│   └── logging_config.py    # Logging setup
├── app.py                   # Main application (unified scraper)
├── pyproject.toml           # Project dependencies
└── README.md                # This file
```

---

## 🤝 Contributing

Pull requests are welcome! For major changes, please open an issue first to discuss what you'd like to change.

---

## 📄 License

MIT License - feel free to use this for your own arbitrage operations!

---

## 🙏 Acknowledgments

Built for instrument flippers, collectors, and music gear enthusiasts looking to make smarter buying and selling decisions.

Happy flipping! 💎🎺
