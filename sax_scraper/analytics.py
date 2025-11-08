"""Analytics and statistics utilities for pricing data."""

import statistics
from typing import List, Dict, Optional


def calculate_price_stats(prices: List[float]) -> Dict[str, Optional[float]]:
    """Calculate comprehensive price statistics.

    Args:
        prices: List of prices

    Returns:
        Dictionary with price statistics including median, bid, ask, min, max
    """
    if not prices:
        return {
            "median": None,
            "bid": None,
            "ask": None,
            "min": None,
            "max": None,
            "count": 0
        }

    stats = {
        "count": len(prices),
        "min": min(prices),
        "max": max(prices)
    }

    # Median
    stats["median"] = statistics.median(prices) if len(prices) > 0 else None

    # Bid = 10th percentile, Ask = 90th percentile
    if len(prices) >= 2:
        quantiles = statistics.quantiles(prices, n=10)
        stats["bid"] = quantiles[0]  # 10th percentile
        stats["ask"] = quantiles[8]  # 90th percentile
    else:
        # Fallback for single data point
        stats["bid"] = stats["min"]
        stats["ask"] = stats["max"]

    return stats


def format_price(price: Optional[float], prefix: str = "$", decimals: int = 0) -> str:
    """Format a price value for display.

    Args:
        price: Price value to format
        prefix: Currency prefix (default: "$")
        decimals: Number of decimal places (default: 0)

    Returns:
        Formatted price string or "N/A" if price is None
    """
    if price is None:
        return "N/A"
    return f"{prefix}{price:,.{decimals}f}"


def extract_prices(listings: List[dict], price_key: str = "price") -> List[float]:
    """Extract valid prices from a list of listings.

    Args:
        listings: List of listing dictionaries
        price_key: Key to extract price from (default: "price")

    Returns:
        List of valid prices (excluding None/invalid values)
    """
    prices = []
    for listing in listings:
        price = listing.get(price_key)
        if price is not None and isinstance(price, (int, float)) and price > 0:
            prices.append(float(price))
    return prices


def calculate_optimal_bins(data_size: int, max_bins: int = 16, min_bins: int = 5) -> int:
    """Calculate optimal number of histogram bins based on data size.

    Args:
        data_size: Number of data points
        max_bins: Maximum number of bins (default: 16)
        min_bins: Minimum number of bins (default: 5)

    Returns:
        Optimal number of bins
    """
    # Use sqrt rule as a starting point, then constrain
    optimal = int(data_size ** 0.5)
    return max(min_bins, min(max_bins, optimal))
