"""Streamlit web interface for eBay auction scraper."""

import asyncio
import json
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from sax_scraper.config import SearchCriteria, ScraperConfig
from sax_scraper.main import scrape_and_analyze
from sax_scraper.llm_analyzer import LLMAnalyzer

# Load environment variables from .env file
load_dotenv()


def sanitize_filename(text: str) -> str:
    """Sanitize text for use in filenames.

    Args:
        text: Text to sanitize

    Returns:
        Sanitized filename-safe string
    """
    # Remove or replace invalid characters
    text = re.sub(r'[<>:"/\\|?*]', '', text)
    # Replace spaces with underscores
    text = text.replace(' ', '_')
    # Limit length
    text = text[:50]
    # Remove trailing dots or spaces
    text = text.rstrip('. ')
    return text


def load_filter_presets() -> dict:
    """Load saved filter presets from JSON file.

    Returns:
        Dictionary of presets (name -> filter config)
    """
    presets_file = Path("filter_presets.json")
    if presets_file.exists():
        try:
            with open(presets_file, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_filter_presets(presets: dict) -> None:
    """Save filter presets to JSON file.

    Args:
        presets: Dictionary of presets to save
    """
    presets_file = Path("filter_presets.json")
    try:
        with open(presets_file, 'w') as f:
            json.dump(presets, f, indent=2)
    except Exception as e:
        st.error(f"Failed to save presets: {str(e)}")


def save_current_filters_as_preset(name: str, filters: dict) -> bool:
    """Save current filter configuration as a named preset.

    Args:
        name: Preset name
        filters: Dictionary of filter values

    Returns:
        True if saved successfully
    """
    presets = load_filter_presets()
    presets[name] = filters
    save_filter_presets(presets)
    return True


def delete_filter_preset(name: str) -> bool:
    """Delete a saved filter preset.

    Args:
        name: Preset name to delete

    Returns:
        True if deleted successfully
    """
    presets = load_filter_presets()
    if name in presets:
        del presets[name]
        save_filter_presets(presets)
        return True
    return False


def save_results_to_file(
    results: dict,
    search_query: str,
    ebay_url: str,
    output_dir: str = "scrape_results",
) -> str:
    """Save scraping results to a JSON file.

    Args:
        results: Results dictionary with analysis and listings
        search_query: The search query used
        ebay_url: The eBay URL that was scraped
        output_dir: Directory to save results

    Returns:
        Path to the saved file
    """
    # Create output directory
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)

    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_query = sanitize_filename(search_query)
    filename = f"{safe_query}_{timestamp}.json"
    filepath = output_path / filename

    # Prepare data to save
    save_data = {
        "search_query": search_query,
        "search_url": ebay_url,
        "scraped_at": datetime.now().isoformat(),
        "analysis": results["analysis"],
        "listings": results["listings"],
        "total_scraped": results.get("total_scraped", 0),
    }

    # Add LLM analysis if available
    if "llm_analysis" in results:
        save_data["llm_analysis"] = results["llm_analysis"]

    # Save to file
    with open(filepath, 'w') as f:
        json.dump(save_data, f, indent=2)

    return str(filepath)


def build_ebay_url(
    search_keywords: str,
    min_price: float = None,
    max_price: float = None,
    sold_items: bool = True,
    completed_items: bool = True,
    us_only: bool = True,
    category: str = "0",
    title_desc_search: bool = False,
    condition: list = None,
    buying_format: str = None,
    free_shipping: bool = False,
    sort_order: str = "16",
) -> str:
    """Build eBay search URL from parameters.

    Args:
        search_keywords: Search terms
        min_price: Minimum price
        max_price: Maximum price
        sold_items: Include only sold items
        completed_items: Include completed listings
        us_only: US sellers only
        category: eBay category ID (0 = all, 16231 = Saxophones)
        title_desc_search: Search in title and description (vs title only)
        condition: List of condition codes (1000=New, 3000=Used, 7000=Parts)
        buying_format: "Auction", "FixedPrice", or None for all
        free_shipping: Free shipping only
        sort_order: "10"=Best Match, "12"=Price+Shipping Low, "16"=Newly Listed

    Returns:
        Complete eBay search URL
    """
    base_url = "https://www.ebay.com/sch/i.html"

    params = {
        "_nkw": search_keywords,
        "_sacat": category,
        "_from": "R40",
    }

    # Search scope (title only vs title+description)
    params["LH_TitleDesc"] = "1" if title_desc_search else "0"

    # Sold/Completed filters
    if sold_items:
        params["LH_Sold"] = "1"

    if completed_items:
        params["LH_Complete"] = "1"

    # Price range
    if min_price is not None:
        params["_udlo"] = str(int(min_price))

    if max_price is not None:
        params["_udhi"] = str(int(max_price))

    # Item location
    if us_only:
        params["LH_PrefLoc"] = "1"

    # Condition filters
    if condition:
        params["LH_ItemCondition"] = "|".join(str(c) for c in condition)

    # Buying format
    if buying_format == "Auction":
        params["LH_Auction"] = "1"
    elif buying_format == "FixedPrice":
        params["LH_BIN"] = "1"

    # Free shipping
    if free_shipping:
        params["LH_FS"] = "1"

    # Sort order
    params["_sop"] = sort_order

    query_string = urlencode(params)
    return f"{base_url}?{query_string}"


def main():
    """Main Streamlit application."""
    st.set_page_config(
        page_title="eBay Auction Scraper",
        page_icon="🔍",
        layout="wide",
    )

    st.title("🔍 eBay Sold Auction Scraper")
    st.markdown(
        "Scrape and analyze sold eBay listings with customizable filters and criteria."
    )

    # Initialize session state
    if "results" not in st.session_state:
        st.session_state.results = None
    if "scraping" not in st.session_state:
        st.session_state.scraping = False
    if "batch_analyses" not in st.session_state:
        st.session_state.batch_analyses = None
    if "analyzing" not in st.session_state:
        st.session_state.analyzing = False
    if "enhanced_data" not in st.session_state:
        st.session_state.enhanced_data = None
    if "enhancing" not in st.session_state:
        st.session_state.enhancing = False
    if "arbitrage_data" not in st.session_state:
        st.session_state.arbitrage_data = None
    if "analyzing_arbitrage" not in st.session_state:
        st.session_state.analyzing_arbitrage = False
    if "loaded_preset" not in st.session_state:
        st.session_state.loaded_preset = None

    # Add clear button in sidebar for resetting state
    with st.sidebar:
        if st.button("🔄 Clear Results", help="Clear cached results and start fresh"):
            st.session_state.results = None
            st.session_state.batch_analyses = None
            st.session_state.enhanced_data = None
            st.session_state.enhancing = False
            st.session_state.arbitrage_data = None
            st.session_state.analyzing_arbitrage = False
            st.rerun()

    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Configuration")

        # Filter Presets Section
        with st.expander("💾 Filter Presets", expanded=False):
            presets = load_filter_presets()

            if presets:
                # Select and load preset
                preset_names = ["-- Select Preset --"] + list(presets.keys())
                selected_preset = st.selectbox(
                    "Load Saved Preset",
                    options=preset_names,
                    help="Select a previously saved filter configuration"
                )

                col1, col2 = st.columns(2)
                with col1:
                    if st.button("📥 Load", disabled=selected_preset == "-- Select Preset --"):
                        if selected_preset != "-- Select Preset --":
                            st.session_state.loaded_preset = presets[selected_preset]
                            st.success(f"✅ Loaded '{selected_preset}'")
                            st.rerun()

                with col2:
                    if st.button("🗑️ Delete", disabled=selected_preset == "-- Select Preset --"):
                        if selected_preset != "-- Select Preset --":
                            delete_filter_preset(selected_preset)
                            st.success(f"🗑️ Deleted '{selected_preset}'")
                            st.rerun()
            else:
                st.info("No saved presets yet. Save your current filters below!")

            # Save current filters
            st.divider()
            new_preset_name = st.text_input(
                "Save Current Filters As",
                placeholder="e.g., Alto Sax Under $1000",
                help="Give this filter configuration a name"
            )

            if st.button("💾 Save Current Filters", disabled=not new_preset_name):
                # This will be filled in after we have all the filter values
                st.session_state.save_preset_name = new_preset_name

        # Get defaults from loaded preset or use defaults
        preset = st.session_state.loaded_preset or {}

        # ===== STAGE 1: EBAY QUERY PARAMETERS =====
        st.markdown("### 📋 eBay Search Parameters")
        st.caption("Configure your eBay search")

        # Search keywords
        search_keywords = st.text_input(
            "Search Keywords",
            value=preset.get("search_keywords", "saxophone"),
            help="Enter the item you want to search for",
        )

        # Sort order (moved to top)
        sort_options = [
            ("Best Match", "10"),
            ("Price + Shipping: Lowest First", "12"),
            ("Price + Shipping: Highest First", "13"),
            ("Newly Listed", "16"),
            ("End Date: Newly Listed", "16"),
        ]
        default_sort_index = next((i for i, opt in enumerate(sort_options) if opt[1] == preset.get("sort_order", "13")), 2)
        sort_order = st.selectbox(
            "Sort Results By",
            options=sort_options,
            format_func=lambda x: x[0],
            index=default_sort_index,
            help="How eBay should sort the search results",
        )

        # Price range
        col1, col2 = st.columns(2)
        with col1:
            min_price = st.number_input(
                "Min Price ($)",
                min_value=0,
                value=preset.get("min_price", 0),
                step=50,
                help="0 = no minimum",
            )
        with col2:
            max_price = st.number_input(
                "Max Price ($)",
                min_value=0,
                value=preset.get("max_price", 0),
                step=100,
                help="0 = no maximum",
            )

        # Status filters
        sold_items = st.checkbox("Sold Items Only", value=preset.get("sold_items", True))
        us_only = st.checkbox("US Sellers Only", value=preset.get("us_only", True))

        # Condition filters
        # eBay condition codes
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
            default=preset.get("condition_selection", []),
            help="Leave empty to show all conditions",
        )

        ebay_condition_codes = [condition_map[c] for c in condition_selection] if condition_selection else None

        # Buying format
        buying_format_options = ["All", "Auction", "Buy It Now"]
        default_format_index = buying_format_options.index(preset.get("buying_format", "All"))
        buying_format = st.selectbox(
            "Listing Type",
            options=buying_format_options,
            index=default_format_index,
            help="Filter by listing format",
        )

        buying_format_param = None
        if buying_format == "Auction":
            buying_format_param = "Auction"
        elif buying_format == "Buy It Now":
            buying_format_param = "FixedPrice"

        # Scrape button
        st.markdown("")  # Small spacing
        scrape_button = st.button(
            "🔍 Scrape Listings",
            type="primary",
            width="stretch",
            disabled=st.session_state.scraping,
            help="Scrape eBay listings",
        )

        # Set default values for removed filters
        required_keywords = ""
        excluded_keywords = ""
        min_bids = 0
        condition_options = []

        st.divider()

        st.subheader("Scraper Settings")

        # Scraper configuration
        max_pages = st.slider(
            "Max Pages to Scrape",
            min_value=1,
            max_value=10,
            value=preset.get("max_pages", 1),
            help="More pages = more listings but slower (start with 1 for testing)",
        )

        deep_scrape = st.checkbox(
            "Enable Deep Scraping",
            value=preset.get("deep_scrape", False),
            help="Extract detailed info from each listing page (much slower but better AI analysis)",
        )

        if deep_scrape:
            max_listings_to_detail = st.number_input(
                "Max Listings to Deep Scrape",
                min_value=1,
                max_value=50,
                value=preset.get("max_listings_to_detail", 5),
                help="Limit deep scraping for faster results",
            )
        else:
            max_listings_to_detail = None

        # Always run in headless mode
        headless = True

        st.divider()

        # Auto-save option
        auto_save = st.checkbox(
            "Auto-save Results",
            value=False,
            help="Automatically save results to scrape_results/ folder",
        )

        # Stage 2 & 3 buttons
        st.markdown("")  # Small spacing
        enhance_button = st.button(
            "🤖 Stage 2: AI Enhancement",
            width="stretch",
            disabled=not st.session_state.results or st.session_state.enhancing or st.session_state.enhanced_data is not None,
            help="Extract Year, Mfr, Model, etc.",
        )

        arbitrage_button = st.button(
            "💎 Stage 3: Arbitrage",
            width="stretch",
            disabled=not st.session_state.results or st.session_state.analyzing_arbitrage or st.session_state.arbitrage_data is not None,
            help="Analyze market opportunities",
        )

    # Check if save preset was requested and execute save
    if hasattr(st.session_state, 'save_preset_name') and st.session_state.save_preset_name:
        # Collect all current filter values
        current_filters = {
            "search_keywords": search_keywords,
            "sort_order": sort_order[1],
            "min_price": min_price,
            "max_price": max_price,
            "sold_items": sold_items,
            "us_only": us_only,
            "condition_selection": condition_selection,
            "buying_format": buying_format,
            "max_pages": max_pages,
            "deep_scrape": deep_scrape,
            "max_listings_to_detail": max_listings_to_detail,
        }

        # Save the preset
        save_current_filters_as_preset(st.session_state.save_preset_name, current_filters)
        st.success(f"✅ Saved preset '{st.session_state.save_preset_name}'!")

        # Clear the flag and reset loaded_preset to None
        del st.session_state.save_preset_name
        st.session_state.loaded_preset = None
        st.rerun()

    # Load API key silently (no UI)
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")

    # Build eBay URL for all stages
    ebay_url = build_ebay_url(
        search_keywords=search_keywords,
        min_price=min_price if min_price > 0 else None,
        max_price=max_price if max_price > 0 else None,
        sold_items=sold_items,
        completed_items=False,  # Always false
        us_only=us_only,
        category="0",  # All categories
        title_desc_search=False,  # Always search title only
        condition=ebay_condition_codes,
        buying_format=buying_format_param,
        free_shipping=False,  # Always false
        sort_order=sort_order[1],
    )

    # Main content area
    st.markdown("## 📊 Results")

    # Scraping logic
    if scrape_button:
        st.session_state.scraping = True
        # Reset AI-extracted data on new scrape
        st.session_state.enhanced_data = None
        st.session_state.arbitrage_data = None
        st.session_state.batch_analyses = None

        # Build search criteria
        criteria = SearchCriteria(
            min_price=min_price if min_price > 0 else None,
            max_price=max_price if max_price > 0 else None,
            required_keywords=[
                kw.strip() for kw in required_keywords.split(",") if kw.strip()
            ],
            excluded_keywords=[
                kw.strip() for kw in excluded_keywords.split(",") if kw.strip()
            ],
            acceptable_conditions=condition_options if condition_options else [],
            free_shipping_only=False,  # Always false
            min_bids=min_bids if min_bids > 0 else None,
        )

        # Build scraper config
        config = ScraperConfig(
            headless=headless,
            max_pages=max_pages,
            page_delay=1.5,
            deep_scrape=deep_scrape,
            detail_page_delay=1.0,
            max_listings_to_detail=max_listings_to_detail,
            output_file=None,  # Don't save to file
            verbose=False,
        )

        # Progress container
        progress_container = st.container()

        with progress_container:
            st.info(f"🔄 Scraping {max_pages} page(s)... This may take a minute.")
            progress_bar = st.progress(0)
            status_text = st.empty()

            try:
                # Import scraper here to capture output
                from sax_scraper.scraper import EbayScraper
                from sax_scraper.analyzer import ListingAnalyzer

                async def run_scrape():
                    scraper = EbayScraper(headless=config.headless, slow_mo=config.slow_mo)

                    try:
                        status_text.text(f"Scraping {max_pages} page(s)...")
                        progress_bar.progress(10)

                        scrape_result = await scraper.scrape_listings(
                            url=ebay_url,
                            max_pages=config.max_pages,
                            page_delay=config.page_delay,
                            deep_scrape=config.deep_scrape,
                            detail_page_delay=config.detail_page_delay,
                            max_listings_to_detail=config.max_listings_to_detail,
                            start_page=1,
                        )

                        listings = scrape_result["listings"]

                        progress_bar.progress(60)
                        status_text.text(f"Found {len(listings)} listings. Filtering...")

                        progress_bar.progress(80)
                        status_text.text("Analyzing results...")

                        # Filter and analyze listings
                        analyzer = ListingAnalyzer(criteria)
                        filtered_listings = analyzer.filter_listings(listings)
                        analysis = analyzer.analyze(filtered_listings)

                        progress_bar.progress(100)
                        status_text.text("Complete!")

                        return {
                            "analysis": analysis,
                            "listings": filtered_listings,
                            "total_scraped": len(listings),
                        }

                    finally:
                        await scraper.close()

                # Run the async scraper
                results = asyncio.run(run_scrape())

                # Auto-save results
                if auto_save:
                    try:
                        filepath = save_results_to_file(
                            results=results,
                            search_query=search_keywords,
                            ebay_url=ebay_url,
                        )
                        st.info(f"💾 Results saved to: `{filepath}`")
                    except Exception as save_error:
                        st.warning(f"⚠️ Failed to save file: {str(save_error)}")

                st.session_state.results = results

                # Show success message
                total_matching = results['analysis']['matching_listings']
                st.success(f"✅ Scraping complete! Found {total_matching} matching listings.")

            except Exception as e:
                st.error(f"❌ Error during scraping: {str(e)}")
                st.exception(e)

            finally:
                st.session_state.scraping = False

    # Enhanced listing scraper logic
    if enhance_button:
        st.session_state.enhancing = True

        enhance_container = st.container()

        with enhance_container:
            with st.spinner("🔬 Extracting structured data from listings... This may take a minute."):
                try:
                    from sax_scraper.llm_analyzer import LLMAnalyzer

                    llm = LLMAnalyzer(api_key=gemini_api_key)

                    if not llm.is_configured():
                        st.error("❌ Gemini API key not configured. Please set GEMINI_API_KEY.")
                    else:
                        listings = st.session_state.results["listings"]

                        # Extract structured data
                        enhanced_data = llm.extract_structured_data(listings)

                        # Store in session state
                        st.session_state.enhanced_data = enhanced_data

                        st.success(
                            f"✅ Enhanced data extracted! Added {len(enhanced_data)} structured records with "
                            f"manufacturer, year, model, condition, and more."
                        )

                except Exception as e:
                    st.error(f"❌ Error during enhanced extraction: {str(e)}")
                    st.exception(e)

                finally:
                    st.session_state.enhancing = False
                    st.rerun()

    # Arbitrage analysis logic
    if arbitrage_button:
        st.session_state.analyzing_arbitrage = True

        arbitrage_container = st.container()

        with arbitrage_container:
            with st.spinner("💎 Analyzing listings for arbitrage opportunities... This may take a minute."):
                try:
                    from sax_scraper.llm_analyzer import LLMAnalyzer

                    llm = LLMAnalyzer(api_key=gemini_api_key)

                    if not llm.is_configured():
                        st.error("❌ Gemini API key not configured. Please set GEMINI_API_KEY.")
                    else:
                        listings = st.session_state.results["listings"]

                        # Analyze arbitrage opportunities
                        arbitrage_data = llm.analyze_arbitrage_opportunities(listings)

                        # Store in session state
                        st.session_state.arbitrage_data = arbitrage_data

                        # Count high-opportunity listings (score >= 70)
                        high_opportunity = sum(1 for item in arbitrage_data if item.get("arbitrage_score", 0) >= 70)

                        st.success(
                            f"✅ Arbitrage analysis complete! Found {high_opportunity} high-opportunity listings "
                            f"(score ≥ 70) out of {len(arbitrage_data)} total."
                        )

                except Exception as e:
                    st.error(f"❌ Error during arbitrage analysis: {str(e)}")
                    st.exception(e)

                finally:
                    st.session_state.analyzing_arbitrage = False
                    st.rerun()

    # Display results
    if st.session_state.results:

        results = st.session_state.results
        analysis = results["analysis"]
        listings = results["listings"]

        # Summary metrics
        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.metric("Total Scraped", results.get("total_scraped", 0))

        with col2:
            st.metric("Matching Criteria", analysis.get("matching_listings", 0))

        with col3:
            st.metric("Average Price", f"${analysis.get('average_price', 0):.2f}")

        with col4:
            st.metric("Median Price", f"${analysis.get('median_price', 0):.2f}")

        with col5:
            st.metric("Price Range", f"${analysis.get('price_range', 0):.2f}")

        # Additional stats
        st.subheader("📈 Statistics")

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**Price Breakdown**")
            st.write(f"Minimum: ${analysis.get('min_price', 0):.2f}")
            st.write(f"Maximum: ${analysis.get('max_price', 0):.2f}")
            st.write(f"Free Shipping: {analysis.get('free_shipping_count', 0)} listings")

        with col2:
            st.markdown("**Conditions**")
            for condition, count in analysis.get("conditions", {}).items():
                st.write(f"{condition}: {count}")

        # Batch AI Analysis Section
        gemini_api_key = os.getenv("GEMINI_API_KEY", "")

        if gemini_api_key and listings:
            st.divider()
            st.subheader("🤖 AI Analysis")

            # Show overview analysis if available
            if "llm_analysis" in results:
                with st.expander("📊 Overall Insights", expanded=False):
                    st.markdown(results["llm_analysis"])

            # Batch analysis button
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown("**Analyze all listings individually with AI**")
                st.caption(f"Get AI-powered quality and value assessment for each of the {len(listings)} listings")
            with col2:
                analyze_button = st.button(
                    "🚀 Analyze All Listings",
                    type="primary",
                    width="stretch",
                    disabled=st.session_state.analyzing or st.session_state.batch_analyses is not None,
                )

            # Run batch analysis
            if analyze_button:
                st.session_state.analyzing = True
                st.session_state.batch_analyses = None

                with st.spinner(f"🤖 Analyzing {len(listings)} listings with AI... This may take a minute."):
                    try:
                        llm = LLMAnalyzer(api_key=gemini_api_key)
                        batch_analyses = llm.analyze_listings_batch(listings)
                        st.session_state.batch_analyses = batch_analyses
                        st.success(f"✅ Successfully analyzed {len(batch_analyses)} listings!")
                    except Exception as e:
                        st.error(f"❌ Batch analysis failed: {str(e)}")
                    finally:
                        st.session_state.analyzing = False
                        st.rerun()

            # Show status if analyses are available
            if st.session_state.batch_analyses:
                st.success(f"✅ AI analysis complete for {len(st.session_state.batch_analyses)} listings")

        # Listings table
        st.subheader("📋 Matching Listings")

        if listings:
            # Show status of enhanced data and deep scrape
            if st.session_state.enhanced_data:
                st.success(f"✨ AI data available - showing {len(st.session_state.enhanced_data)} records with Year, Manufacturer, Model, Condition, and Finish")
            else:
                st.warning("⚠️ Run '🔬 Enhanced Listing Scraper' to extract Year, Manufacturer, Model, Condition, and Finish with AI")

            # Check if deep scrape data is available
            has_seller_data = any(listing.get("seller") for listing in listings)
            if not has_seller_data:
                st.info("💡 Enable 'Deep Scraping' in settings to capture Seller info (username, ratings, quality)")

            # Convert to DataFrame for better display
            df_data = []
            for idx, listing in enumerate(listings):
                # Start with basic listing data
                row = {}

                # Get enhanced data if available
                if st.session_state.enhanced_data and idx < len(st.session_state.enhanced_data):
                    enhanced = st.session_state.enhanced_data[idx]
                    row["Title"] = listing.get("title", "")
                    row["Year"] = enhanced.get("year", "Unknown")
                    row["Price"] = listing.get('price', 0)
                    row["Condition"] = enhanced.get("condition", "Unknown")
                    row["Manufacturer"] = enhanced.get("manufacturer", "Unknown")
                    row["Model"] = enhanced.get("model", "Unknown")
                    row["Finish"] = enhanced.get("finish", "Unknown")
                    row["Seller"] = listing.get("seller", "N/A")
                    row["Seller Ratings"] = listing.get("seller_feedback", "N/A")
                    row["Seller Quality"] = listing.get("seller_rating", "N/A")

                    # Add arbitrage data if available
                    if st.session_state.arbitrage_data and idx < len(st.session_state.arbitrage_data):
                        arb = st.session_state.arbitrage_data[idx]
                        row["Arb Score"] = arb.get("arbitrage_score", 0)
                        row["Market Low"] = arb.get("estimated_market_low", 0)
                        row["Market High"] = arb.get("estimated_market_high", 0)
                        row["Bid-Ask Spread"] = arb.get("bid_ask_spread", "N/A")
                        row["Opportunity"] = arb.get("opportunity_notes", "")

                    row["Link"] = listing.get("link", "")
                else:
                    # If no enhanced data, show placeholder values
                    row["Title"] = listing.get("title", "")
                    row["Year"] = "N/A"
                    row["Price"] = listing.get('price', 0)
                    row["Condition"] = listing.get("condition", "Unknown")
                    row["Manufacturer"] = "N/A"
                    row["Model"] = "N/A"
                    row["Finish"] = "N/A"
                    row["Seller"] = listing.get("seller", "N/A")
                    row["Seller Ratings"] = listing.get("seller_feedback", "N/A")
                    row["Seller Quality"] = listing.get("seller_rating", "N/A")

                    # Add arbitrage placeholders if analysis was run
                    if st.session_state.arbitrage_data and idx < len(st.session_state.arbitrage_data):
                        arb = st.session_state.arbitrage_data[idx]
                        row["Arb Score"] = arb.get("arbitrage_score", 0)
                        row["Market Low"] = arb.get("estimated_market_low", 0)
                        row["Market High"] = arb.get("estimated_market_high", 0)
                        row["Bid-Ask Spread"] = arb.get("bid_ask_spread", "N/A")
                        row["Opportunity"] = arb.get("opportunity_notes", "")

                    row["Link"] = listing.get("link", "")

                df_data.append(row)

            df = pd.DataFrame(df_data)

            # Display with clickable links
            st.dataframe(
                df,
                column_config={
                    "Title": st.column_config.TextColumn(
                        "Title",
                        width="medium",
                        help="eBay listing title"
                    ),
                    "Year": st.column_config.TextColumn(
                        "Year",
                        width=70,
                        help="Year extracted by AI"
                    ),
                    "Price": st.column_config.NumberColumn(
                        "Price",
                        width=90,
                        format="$%.2f",
                        help="Sold price in USD"
                    ),
                    "Condition": st.column_config.TextColumn(
                        "Condition",
                        width=110,
                        help="Item condition extracted by AI"
                    ),
                    "Manufacturer": st.column_config.TextColumn(
                        "Mfr",
                        width=100,
                        help="Manufacturer extracted by AI"
                    ),
                    "Model": st.column_config.TextColumn(
                        "Model",
                        width=120,
                        help="Model extracted by AI"
                    ),
                    "Finish": st.column_config.TextColumn(
                        "Finish",
                        width=100,
                        help="Finish/color extracted by AI"
                    ),
                    "Seller": st.column_config.TextColumn(
                        "Seller",
                        width=110,
                        help="eBay seller username"
                    ),
                    "Seller Ratings": st.column_config.TextColumn(
                        "Ratings",
                        width=90,
                        help="Total seller feedback count"
                    ),
                    "Seller Quality": st.column_config.TextColumn(
                        "Quality",
                        width=90,
                        help="Seller feedback percentage"
                    ),
                    "Arb Score": st.column_config.NumberColumn(
                        "Arb",
                        width=60,
                        format="%d",
                        help="Arbitrage score (0-100, higher = better opportunity)"
                    ),
                    "Market Low": st.column_config.NumberColumn(
                        "Mkt Low",
                        width=90,
                        format="$%.0f",
                        help="Estimated low market value"
                    ),
                    "Market High": st.column_config.NumberColumn(
                        "Mkt High",
                        width=90,
                        format="$%.0f",
                        help="Estimated high market value"
                    ),
                    "Bid-Ask Spread": st.column_config.TextColumn(
                        "Spread",
                        width=140,
                        help="Price difference vs market"
                    ),
                    "Opportunity": st.column_config.TextColumn(
                        "Analysis",
                        width="large",
                        help="Market analysis and opportunity notes"
                    ),
                    "Link": st.column_config.LinkColumn(
                        "Link",
                        width=80,
                        help="Click to view listing on eBay"
                    ),
                },
                hide_index=True,
                width="stretch",
                height=600,
            )

            # Individual detailed listing analysis (for deep scraped items)
            if gemini_api_key:
                st.divider()
                st.subheader("🔍 Deep Dive Analysis")
                st.caption("Detailed AI analysis for highest-priced listings only")

                # Only show if we have deep scraped data
                deep_scraped_listings = [
                    l for l in listings if l.get('description') or l.get('item_specifics')
                ]

                if deep_scraped_listings:
                    # Filter to only highest-priced items
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.markdown("**Get an in-depth analysis of high-value listings**")
                    with col2:
                        top_n = st.number_input(
                            "Top N by price",
                            min_value=1,
                            max_value=len(deep_scraped_listings),
                            value=min(5, len(deep_scraped_listings)),
                            help="Number of highest-priced listings to analyze",
                        )

                    # Sort by price (descending) and take top N
                    sorted_listings = sorted(
                        deep_scraped_listings,
                        key=lambda x: x.get('price', 0),
                        reverse=True
                    )[:top_n]

                    listing_titles = [
                        f"${l.get('price', 0):.2f} - {l.get('title', 'Unknown')[:60]}..."
                        for l in sorted_listings
                    ]

                    st.info(f"💰 Showing top {len(sorted_listings)} highest-priced listings with full details")

                    selected_idx = st.selectbox(
                        "Select a high-value listing for detailed AI analysis:",
                        range(len(listing_titles)),
                        format_func=lambda x: listing_titles[x],
                    )

                    if st.button("🤖 Deep Analyze Selected Listing", type="secondary"):
                        with st.spinner("Analyzing instrument in detail..."):
                            llm = LLMAnalyzer(api_key=gemini_api_key)
                            selected_listing = sorted_listings[selected_idx]
                            detailed_analysis = llm.analyze_single_listing(selected_listing)

                            st.markdown("### Deep Analysis Result")
                            st.markdown(detailed_analysis)

                            # Show listing details
                            st.markdown("---")
                            st.markdown(f"**Price:** ${selected_listing.get('price', 0):.2f}")
                            st.markdown(f"**Condition:** {selected_listing.get('condition', 'Unknown')}")
                            if selected_listing.get('brand'):
                                st.markdown(f"**Brand:** {selected_listing['brand']}")
                            if selected_listing.get('model'):
                                st.markdown(f"**Model:** {selected_listing['model']}")
                            if selected_listing.get('seller'):
                                st.markdown(f"**Seller:** {selected_listing['seller']}")
                                if selected_listing.get('seller_rating'):
                                    st.markdown(f"**Seller Rating:** {selected_listing['seller_rating']}")

                            # Show link
                            if selected_listing.get('link'):
                                st.markdown(f"[🔗 View listing on eBay]({selected_listing['link']})")
                else:
                    st.info("💡 Enable deep scraping to get detailed AI analysis with full descriptions and specs!")

            # Download options
            st.subheader("💾 Download Results")

            col1, col2 = st.columns(2)

            with col1:
                # JSON download
                json_data = json.dumps(
                    {
                        "analysis": analysis,
                        "listings": listings,
                        "scraped_at": datetime.now().isoformat(),
                        "search_url": ebay_url,
                    },
                    indent=2,
                )

                st.download_button(
                    label="Download JSON",
                    data=json_data,
                    file_name=f"ebay_scrape_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json",
                )

            with col2:
                # CSV download
                csv_data = df.to_csv(index=False)

                st.download_button(
                    label="Download CSV",
                    data=csv_data,
                    file_name=f"ebay_scrape_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv",
                )

        else:
            st.warning("No listings matched your criteria. Try adjusting the filters.")

    # Footer
    st.divider()
    st.markdown(
        """
        <div style='text-align: center; color: gray; font-size: 0.9em;'>
            Built with Streamlit • Powered by Playwright
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
