"""Reusable UI components for Streamlit pages."""

import statistics
from typing import List, Optional

import plotly.express as px
import streamlit as st

from .analytics import calculate_price_stats, format_price, calculate_optimal_bins


def display_price_metrics(prices: List[float]):
    """Display price metrics in a 4-column layout.

    Args:
        prices: List of prices
    """
    # Calculate statistics
    stats = calculate_price_stats(prices)

    # Create 4-column layout
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Listings", stats["count"])

    with col2:
        st.metric("Median Price", format_price(stats["median"]))

    with col3:
        st.metric("Bid Price", format_price(stats["bid"]))

    with col4:
        st.metric("Ask Price", format_price(stats["ask"]))


def display_price_histogram(
    prices: List[float],
    title: str = "Distribution of Sold Prices",
    height: int = 400,
    show_percentile_lines: bool = True
):
    """Display an interactive price distribution histogram.

    Args:
        prices: List of prices
        title: Chart title
        height: Chart height in pixels
        show_percentile_lines: Whether to show bid/median/ask lines
    """
    if not prices or len(prices) < 2:
        st.info("Need at least 2 data points to display histogram")
        return

    st.subheader("📊 Price Distribution")

    # Calculate optimal number of bins
    num_buckets = calculate_optimal_bins(len(prices))

    # Create histogram
    fig = px.histogram(
        x=prices,
        nbins=num_buckets,
        labels={'x': 'Price ($)', 'y': 'Count'},
        title=title
    )

    # Add percentile lines if requested
    if show_percentile_lines and len(prices) >= 2:
        stats = calculate_price_stats(prices)

        fig.add_vline(
            x=stats["bid"],
            line_dash="dash",
            line_color="green",
            annotation_text="Bid (10th %ile)",
            annotation_position="top"
        )
        fig.add_vline(
            x=stats["median"],
            line_dash="dash",
            line_color="blue",
            annotation_text="Median",
            annotation_position="top"
        )
        fig.add_vline(
            x=stats["ask"],
            line_dash="dash",
            line_color="red",
            annotation_text="Ask (90th %ile)",
            annotation_position="top"
        )

    fig.update_layout(showlegend=False, height=height)
    st.plotly_chart(fig, use_container_width=True)


def display_listings_dataframe(
    listings: List[dict],
    columns_config: dict,
    title: str = "📋 Listings",
    height: int = 600
):
    """Display listings in a configured dataframe.

    Args:
        listings: List of listing dictionaries
        columns_config: Streamlit column configuration dict
        title: Section title
        height: Table height in pixels
    """
    import pandas as pd

    st.subheader(title)

    if not listings:
        st.warning("No listings to display")
        return

    # Convert to DataFrame
    df = pd.DataFrame(listings)

    # Display with configuration
    st.dataframe(
        df,
        column_config=columns_config,
        hide_index=True,
        width='stretch',
        height=height
    )


def create_download_section(data: dict, filename_prefix: str):
    """Create a download section with JSON and CSV options.

    Args:
        data: Data dictionary to download
        filename_prefix: Prefix for downloaded filenames
    """
    import json
    from datetime import datetime
    import pandas as pd

    st.subheader("💾 Download Results")

    col1, col2 = st.columns(2)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    with col1:
        # JSON download
        json_data = json.dumps(data, indent=2)
        st.download_button(
            label="Download JSON",
            data=json_data,
            file_name=f"{filename_prefix}_{timestamp}.json",
            mime="application/json"
        )

    with col2:
        # CSV download
        if 'listings' in data or isinstance(data, list):
            listings = data.get('listings', data) if isinstance(data, dict) else data
            df = pd.DataFrame(listings)
            csv_data = df.to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv_data,
                file_name=f"{filename_prefix}_{timestamp}.csv",
                mime="text/csv"
            )
