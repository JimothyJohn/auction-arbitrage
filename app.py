"""Auction Arbitrage - Main application."""

import asyncio
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from sax_scraper.scraper import EbayScraper
from sax_scraper.reverb_scraper import ReverbScraper
from sax_scraper.config import SearchCriteria, ScraperConfig
from sax_scraper.analyzer import ListingAnalyzer
from sax_scraper.logging_config import setup_logging
from sax_scraper.analytics import extract_prices
from sax_scraper.ui_components import (
    display_price_metrics,
    display_price_histogram,
    create_download_section,
)
from sax_scraper.llm_analyzer import LLMAnalyzer

# Load environment variables
load_dotenv()

# Configure Streamlit page (must be first Streamlit command)
st.set_page_config(
    page_title="Auction Arbitrage",
    page_icon="💎",
    layout="wide",
)

# Setup logging
setup_logging(log_level="INFO", log_file="logs/scraper.log")
logger = logging.getLogger(__name__)


def build_ebay_url(
    search_keywords: str,
    min_price: float = None,
    max_price: float = None,
    sold_items: bool = True,
    us_only: bool = True,
    condition: list = None,
    sort_order: str = "13",
    results_per_page: int = 60,
) -> str:
    """Build eBay search URL from parameters."""
    base_url = "https://www.ebay.com/sch/i.html"

    params = {
        "_nkw": search_keywords,
        "_sacat": "0",
        "_from": "R40",
        "LH_TitleDesc": "0",
        "_sop": sort_order,
        "_ipg": str(results_per_page),
    }

    if sold_items:
        params["LH_Sold"] = "1"

    if min_price is not None:
        params["_udlo"] = str(int(min_price))

    if max_price is not None:
        params["_udhi"] = str(int(max_price))

    if us_only:
        params["LH_PrefLoc"] = "1"

    if condition:
        params["LH_ItemCondition"] = "|".join(str(c) for c in condition)

    query_string = urlencode(params)
    return f"{base_url}?{query_string}"


def build_reverb_url(
    search_query: str,
    product_type: str = "band-and-orchestra",
    category: str = "saxophones",
    condition: str = None,
    show_only_sold: bool = True,
    item_region: str = "US_CON",
    price_min: int = None,
    price_max: int = None,
) -> str:
    """Build Reverb search URL from parameters."""
    base_url = "https://reverb.com/marketplace"

    params = {}

    if search_query:
        params["query"] = search_query
    if product_type:
        params["product_type"] = product_type
    if category:
        params["category"] = category
    if condition:
        params["condition"] = condition
    if show_only_sold:
        params["show_only_sold"] = "true"
    if item_region:
        params["item_region"] = item_region
    if price_min is not None and price_min > 0:
        params["price_min"] = str(price_min)
    if price_max is not None and price_max > 0:
        params["price_max"] = str(price_max)

    query_string = urlencode(params)
    return f"{base_url}?{query_string}"


def map_condition_to_reverb(ebay_conditions: list) -> str:
    """Map eBay condition codes to Reverb condition string."""
    if not ebay_conditions:
        return None

    # eBay: 1000=New, 3000=Used, 7000=Parts
    if "1000" in ebay_conditions or "1500" in ebay_conditions or "2000" in ebay_conditions:
        return "new"
    elif "3000" in ebay_conditions:
        return "used"
    elif "7000" in ebay_conditions:
        return "non-functioning"

    return None


def filter_listings_by_excluded_keywords(listings: list, excluded_keywords_str: str) -> list:
    """Filter out listings containing excluded keywords in the title.

    Args:
        listings: List of listing dictionaries
        excluded_keywords_str: Comma-separated string of keywords to exclude

    Returns:
        Filtered list of listings
    """
    if not excluded_keywords_str or not excluded_keywords_str.strip():
        return listings

    # Parse excluded keywords
    excluded = [kw.strip().lower() for kw in excluded_keywords_str.split(",") if kw.strip()]

    if not excluded:
        return listings

    # Filter listings
    filtered = []
    for listing in listings:
        title = listing.get("title", "").lower()
        # Check if any excluded keyword is in the title
        if not any(keyword in title for keyword in excluded):
            filtered.append(listing)

    return filtered


def main():
    """Main unified scraper page."""
    st.title("💎 Auction Arbitrage Scraper")
    st.markdown("Find profitable deals by analyzing sold listings from eBay and Reverb")

    # Initialize session state
    if "scraper_results" not in st.session_state:
        st.session_state.scraper_results = None
    if "scraper_scraping" not in st.session_state:
        st.session_state.scraper_scraping = False
    if "scraper_enhanced_data" not in st.session_state:
        st.session_state.scraper_enhanced_data = None
    if "scraper_enhancing" not in st.session_state:
        st.session_state.scraper_enhancing = False

    # Add clear button in sidebar
    with st.sidebar:
        if st.button("🔄 Clear Results", help="Clear cached results and start fresh"):
            st.session_state.scraper_results = None
            st.session_state.scraper_enhanced_data = None
            st.rerun()

    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Configuration")

        # Platform selection
        st.markdown("### 🎯 Platform Selection")
        platform_options = ["Both", "eBay Only", "Reverb Only"]
        selected_platform = st.selectbox(
            "Scrape From",
            options=platform_options,
            index=0,
            help="Choose which platform(s) to scrape"
        )

        st.divider()

        # Search parameters
        st.markdown("### 📋 Search Parameters")
        st.caption("Configure your search")

        # Search query
        search_keywords = st.text_input(
            "Search Keywords",
            value="saxophone",
            help="Enter the item you want to search for",
        )

        # Sort order (eBay specific, but we'll show it)
        sort_options = [
            ("Price + Shipping: Highest First", "13"),
            ("Price + Shipping: Lowest First", "12"),
            ("Best Match", "10"),
            ("Newly Listed", "16"),
        ]
        sort_order = st.selectbox(
            "Sort Results By (eBay)",
            options=sort_options,
            format_func=lambda x: x[0],
            index=0,
            help="How eBay should sort the search results",
        )

        # Results per page (eBay specific)
        results_per_page_options = [60, 120, 240]
        results_per_page = st.selectbox(
            "Results Per Page (eBay)",
            options=results_per_page_options,
            index=0,  # Default to 60
            help="Number of results per page on eBay (more results = fewer pages needed)",
        )

        # Price range
        col1, col2 = st.columns(2)
        with col1:
            min_price = st.number_input(
                "Min Price ($)",
                min_value=0,
                value=0,
                step=50,
                help="0 = no minimum",
            )
        with col2:
            max_price = st.number_input(
                "Max Price ($)",
                min_value=0,
                value=0,
                step=100,
                help="0 = no maximum",
            )

        # Condition filters
        condition_map = {
            "New": "1000",
            "Open box": "1500",
            "Certified Refurbished": "2000",
            "Excellent - Refurbished": "2010",
            "Very Good - Refurbished": "2020",
            "Good - Refurbished": "2030",
            "Seller refurbished": "2500",
            "Like New": "2750",
            "Used": "3000",
            "For parts or not working": "7000",
        }

        condition_selection = st.multiselect(
            "Item Condition",
            options=list(condition_map.keys()),
            default=[],
            help="Leave empty to show all conditions",
        )

        ebay_condition_codes = [condition_map[c] for c in condition_selection] if condition_selection else None

        # Filters
        sold_items = st.checkbox("Sold Items Only", value=True)
        us_only = st.checkbox("US Sellers Only", value=True)

        # Excluded keywords
        excluded_keywords = st.text_input(
            "Exclude Keywords (comma-separated)",
            value="",
            placeholder="e.g., mouthpiece, case, stand",
            help="Filter out listings containing these words in the title (case-insensitive)",
        )

        # Scrape button
        st.markdown("")
        scrape_button = st.button(
            "🔍 Scrape Listings",
            type="primary",
            disabled=st.session_state.scraper_scraping,
            help="Start scraping",
        )

        st.divider()

        # Scraper settings
        st.subheader("Scraper Settings")

        max_pages = st.slider(
            "Max Pages to Scrape",
            min_value=1,
            max_value=10,
            value=1,
            help="More pages = more listings but slower",
        )

        deep_scrape = st.checkbox(
            "Enable Deep Scraping",
            value=False,
            help="Extract detailed info from each listing page",
        )

        if deep_scrape:
            max_listings_to_detail = st.number_input(
                "Max Listings to Deep Scrape",
                min_value=1,
                max_value=50,
                value=5,
                help="Limit deep scraping for faster results",
            )
        else:
            max_listings_to_detail = None

        headless = True

        st.divider()

        # Auto-save
        auto_save = st.checkbox(
            "Auto-save Results",
            value=False,
            help="Automatically save results to scrape_results/ folder",
        )

    # Build URLs
    ebay_url = build_ebay_url(
        search_keywords=search_keywords,
        min_price=min_price if min_price > 0 else None,
        max_price=max_price if max_price > 0 else None,
        sold_items=sold_items,
        us_only=us_only,
        condition=ebay_condition_codes,
        sort_order=sort_order[1],
        results_per_page=results_per_page,
    )

    reverb_condition = map_condition_to_reverb(ebay_condition_codes)
    reverb_url = build_reverb_url(
        search_query=search_keywords,
        product_type="band-and-orchestra",
        category="saxophones",
        condition=reverb_condition,
        show_only_sold=sold_items,
        item_region="US_CON" if us_only else None,
        price_min=min_price if min_price > 0 else None,
        price_max=max_price if max_price > 0 else None,
    )

    # Main content area
    st.markdown("## 📊 Results")

    # AI Enhancement button (shown after scraping)
    if st.session_state.scraper_results:
        col1, col2, col3 = st.columns([1, 1, 2])

        with col1:
            # Check if API key is configured
            gemini_api_key = os.getenv("GEMINI_API_KEY", "")

            enhance_button = st.button(
                "🤖 Extract Make/Model/Year",
                disabled=st.session_state.scraper_enhancing or st.session_state.scraper_enhanced_data is not None or not gemini_api_key,
                help="Use AI to extract manufacturer, model, and year from titles (processed in batches of 50)",
                use_container_width=True,
            )

        with col2:
            # Show status
            if st.session_state.scraper_enhanced_data:
                st.success(f"✓ Enhanced {len(st.session_state.scraper_enhanced_data)} listings")
            elif not gemini_api_key:
                st.caption("⚠️ Set GEMINI_API_KEY to enable")
    else:
        enhance_button = False

    # Scraping logic
    if scrape_button:
        if not search_keywords:
            st.error("❌ Please enter search keywords")
        else:
            logger.info(f"Starting scrape: platform={selected_platform}, keywords='{search_keywords}'")
            st.session_state.scraper_scraping = True

            # Progress container
            progress_container = st.container()

            with progress_container:
                progress_bar = st.progress(0)
                status_text = st.empty()

                all_listings = []

                try:
                    # Scrape eBay
                    if selected_platform in ["Both", "eBay Only"]:
                        status_text.text("Scraping eBay...")
                        progress_bar.progress(10)

                        async def scrape_ebay():
                            scraper = EbayScraper(headless=headless, slow_mo=0)
                            try:
                                result = await scraper.scrape_listings(
                                    url=ebay_url,
                                    max_pages=max_pages,
                                    page_delay=1.5,
                                    deep_scrape=deep_scrape,
                                    detail_page_delay=1.0,
                                    max_listings_to_detail=max_listings_to_detail,
                                    start_page=1,
                                )
                                return result["listings"]
                            finally:
                                await scraper.close()

                        ebay_listings = asyncio.run(scrape_ebay())
                        all_listings.extend(ebay_listings)
                        logger.info(f"eBay: Found {len(ebay_listings)} listings")

                        progress_bar.progress(50)

                    # Scrape Reverb
                    if selected_platform in ["Both", "Reverb Only"]:
                        status_text.text("Scraping Reverb...")
                        progress_bar.progress(60 if selected_platform == "Both" else 10)

                        async def scrape_reverb():
                            scraper = ReverbScraper(headless=headless, slow_mo=0)
                            try:
                                result = await scraper.scrape_listings(
                                    url=reverb_url,
                                    max_pages=max_pages,
                                    page_delay=2.0,
                                    deep_scrape=deep_scrape,
                                    detail_page_delay=1.0,
                                    max_listings_to_detail=max_listings_to_detail,
                                    start_page=1,
                                )
                                return result["listings"]
                            finally:
                                await scraper.close()

                        reverb_listings = asyncio.run(scrape_reverb())
                        all_listings.extend(reverb_listings)
                        logger.info(f"Reverb: Found {len(reverb_listings)} listings")

                        progress_bar.progress(90)

                    status_text.text("Complete")
                    progress_bar.progress(100)

                    # Store results
                    st.session_state.scraper_results = {
                        "listings": all_listings,
                        "platform": selected_platform,
                        "search_keywords": search_keywords,
                    }

                    # Auto-save
                    if auto_save:
                        try:
                            output_path = Path("scrape_results")
                            output_path.mkdir(exist_ok=True)
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            filename = f"combined_{search_keywords.replace(' ', '_')}_{timestamp}.json"
                            filepath = output_path / filename

                            with open(filepath, 'w') as f:
                                json.dump({
                                    "platform": selected_platform,
                                    "search_keywords": search_keywords,
                                    "scraped_at": datetime.now().isoformat(),
                                    "total_listings": len(all_listings),
                                    "listings": all_listings,
                                }, f, indent=2)

                            st.info(f"💾 Results saved to: `{filepath}`")
                            logger.info(f"Results saved to: {filepath}")
                        except Exception as save_error:
                            st.warning(f"⚠️ Failed to save file: {str(save_error)}")
                            logger.error(f"Failed to save file: {save_error}", exc_info=True)

                    logger.info(f"Scraping complete: {len(all_listings)} total listings")

                except Exception as e:
                    logger.error(f"Error during scraping: {e}", exc_info=True)
                    st.error(f"❌ Error during scraping: {str(e)}")
                    st.exception(e)

                finally:
                    st.session_state.scraper_scraping = False

    # AI Enhancement logic
    if enhance_button:
        st.session_state.scraper_enhancing = True

        enhance_container = st.container()

        with enhance_container:
            progress_bar = st.progress(0)
            status_text = st.empty()

            try:
                # Load API key
                gemini_api_key = os.getenv("GEMINI_API_KEY", "")
                llm = LLMAnalyzer(api_key=gemini_api_key)

                if not llm.is_configured():
                    st.error("❌ Gemini API key not configured. Please set GEMINI_API_KEY environment variable.")
                    logger.error("Gemini API not configured")
                else:
                    listings = st.session_state.scraper_results["listings"]
                    total_listings = len(listings)

                    status_text.text(f"Processing {total_listings} listings in batches of 50...")
                    logger.info(f"Starting AI enhancement for {total_listings} listings")

                    # Split into batches of 50
                    batch_size = 50
                    all_enhanced_data = []

                    for batch_num, i in enumerate(range(0, total_listings, batch_size), 1):
                        batch = listings[i:i + batch_size]
                        total_batches = (total_listings + batch_size - 1) // batch_size

                        status_text.text(f"Processing batch {batch_num}/{total_batches} ({len(batch)} listings)...")
                        progress = int((batch_num / total_batches) * 100)
                        progress_bar.progress(progress)

                        logger.info(f"Processing batch {batch_num}/{total_batches}")

                        # Extract structured data for this batch
                        batch_enhanced = llm.extract_structured_data(batch)
                        all_enhanced_data.extend(batch_enhanced)

                    # Store enhanced data
                    st.session_state.scraper_enhanced_data = all_enhanced_data

                    progress_bar.progress(100)
                    status_text.text("Complete")

                    logger.info(f"AI enhancement complete: {len(all_enhanced_data)} records processed")

            except Exception as e:
                logger.error(f"Error during AI enhancement: {e}", exc_info=True)
                st.error(f"❌ Error during enhancement: {str(e)}")
                st.exception(e)

            finally:
                st.session_state.scraper_enhancing = False
                st.rerun()

    # Display results
    if st.session_state.scraper_results:
        results = st.session_state.scraper_results
        all_listings = results["listings"]

        # Apply excluded keywords filter
        listings = filter_listings_by_excluded_keywords(all_listings, excluded_keywords)

        # Show filter info if keywords are being filtered
        if excluded_keywords.strip() and len(listings) < len(all_listings):
            filtered_count = len(all_listings) - len(listings)
            st.info(f"🔍 Filtered out {filtered_count} listing(s) containing excluded keywords: {excluded_keywords}")

        # Price metrics and distribution
        prices = extract_prices(listings)

        if prices:
            display_price_metrics(prices)

        display_price_histogram(prices)

        # Listings table
        st.subheader("📋 Listings")

        if listings:
            # Convert to DataFrame
            df_data = []
            for idx, listing in enumerate(listings):
                row = {
                    "Platform": listing.get("platform", "Unknown"),
                    "Title": listing.get("title", ""),
                    "Price": listing.get('price', 0),
                    "Condition": listing.get("condition", "Unknown"),
                }

                # Add enhanced data if available
                if st.session_state.scraper_enhanced_data and idx < len(st.session_state.scraper_enhanced_data):
                    enhanced = st.session_state.scraper_enhanced_data[idx]
                    row["Manufacturer"] = enhanced.get("manufacturer", "Unknown")
                    row["Model"] = enhanced.get("model", "Unknown")
                    row["Year"] = enhanced.get("year", "Unknown")

                row["Link"] = listing.get("link", "")

                # Add platform-specific fields
                if listing.get("platform") == "eBay":
                    if listing.get("seller"):
                        row["Seller"] = listing["seller"]
                    if listing.get("seller_feedback_count"):
                        row["Seller Ratings"] = listing["seller_feedback_count"]
                    if listing.get("seller_positive_rating"):
                        row["Seller Quality"] = listing["seller_positive_rating"]
                elif listing.get("platform") == "Reverb":
                    if listing.get("seller"):
                        row["Seller"] = listing["seller"]
                    if listing.get("location"):
                        row["Location"] = listing["location"]

                df_data.append(row)

            df = pd.DataFrame(df_data)

            # Display with configuration
            column_config = {
                "Platform": st.column_config.TextColumn(
                    "Platform",
                    width=80,
                    help="Marketplace platform"
                ),
                "Title": st.column_config.TextColumn(
                    "Title",
                    width="large",
                    help="Listing title"
                ),
                "Price": st.column_config.NumberColumn(
                    "Price",
                    width=90,
                    format="$%.2f",
                    help="Sold price in USD"
                ),
                "Condition": st.column_config.TextColumn(
                    "Condition",
                    width=120,
                    help="Item condition"
                ),
            }

            # Add AI-enhanced columns if available
            if st.session_state.scraper_enhanced_data:
                column_config["Manufacturer"] = st.column_config.TextColumn(
                    "Manufacturer",
                    width=110,
                    help="Brand/maker extracted by AI"
                )
                column_config["Model"] = st.column_config.TextColumn(
                    "Model",
                    width=120,
                    help="Model name/number extracted by AI"
                )
                column_config["Year"] = st.column_config.TextColumn(
                    "Year",
                    width=70,
                    help="Year extracted by AI"
                )

            column_config["Link"] = st.column_config.LinkColumn(
                "Link",
                width=80,
                help="View listing"
            )

            # Add optional columns if they exist
            if "Seller" in df.columns:
                column_config["Seller"] = st.column_config.TextColumn("Seller", width=110)
            if "Seller Ratings" in df.columns:
                column_config["Seller Ratings"] = st.column_config.NumberColumn("Ratings", width=90)
            if "Seller Quality" in df.columns:
                column_config["Seller Quality"] = st.column_config.NumberColumn("Quality", width=90, format="%.1f%%")
            if "Location" in df.columns:
                column_config["Location"] = st.column_config.TextColumn("Location", width=120)

            st.dataframe(
                df,
                column_config=column_config,
                hide_index=True,
                use_container_width=True,
                height=600,
            )

            # Download section
            download_data = {
                "platform": results["platform"],
                "search_keywords": results["search_keywords"],
                "scraped_at": datetime.now().isoformat(),
                "total_listings": len(listings),
                "listings": listings,
            }
            create_download_section(download_data, "combined_scrape")

        else:
            st.warning("No listings found. Try adjusting your search parameters.")


main()
