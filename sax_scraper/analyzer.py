"""Analyzer for filtering and analyzing auction listings."""

import json
from typing import List, Dict, Any
from pathlib import Path

from .config import SearchCriteria


class ListingAnalyzer:
    """Analyzer for auction listings."""

    def __init__(self, criteria: SearchCriteria):
        """Initialize the analyzer.

        Args:
            criteria: Search criteria for filtering listings
        """
        self.criteria = criteria

    def filter_listings(self, listings: List[dict]) -> List[dict]:
        """Filter listings based on criteria.

        Args:
            listings: List of listing dictionaries

        Returns:
            List of listings that match the criteria
        """
        return [listing for listing in listings if self.criteria.matches(listing)]

    def analyze(self, listings: List[dict]) -> Dict[str, Any]:
        """Analyze listings and generate statistics.

        Args:
            listings: List of listing dictionaries

        Returns:
            Dictionary with analysis results
        """
        if not listings:
            return {
                'total_listings': 0,
                'matching_listings': 0,
                'average_price': 0,
                'min_price': 0,
                'max_price': 0,
                'price_range': 0,
            }

        prices = [listing['price'] for listing in listings if listing.get('price')]

        analysis = {
            'total_listings': len(listings),
            'matching_listings': len(listings),
            'average_price': sum(prices) / len(prices) if prices else 0,
            'min_price': min(prices) if prices else 0,
            'max_price': max(prices) if prices else 0,
            'price_range': max(prices) - min(prices) if prices else 0,
            'median_price': self._calculate_median(prices),
            'conditions': self._count_conditions(listings),
            'free_shipping_count': sum(1 for l in listings if l.get('free_shipping')),
        }

        return analysis

    @staticmethod
    def _calculate_median(prices: List[float]) -> float:
        """Calculate median price.

        Args:
            prices: List of prices

        Returns:
            Median price
        """
        if not prices:
            return 0

        sorted_prices = sorted(prices)
        n = len(sorted_prices)

        if n % 2 == 0:
            return (sorted_prices[n // 2 - 1] + sorted_prices[n // 2]) / 2
        else:
            return sorted_prices[n // 2]

    @staticmethod
    def _count_conditions(listings: List[dict]) -> Dict[str, int]:
        """Count listings by condition.

        Args:
            listings: List of listing dictionaries

        Returns:
            Dictionary mapping conditions to counts
        """
        conditions = {}
        for listing in listings:
            condition = listing.get('condition', 'Unknown')
            conditions[condition] = conditions.get(condition, 0) + 1
        return conditions

    def save_results(
        self, listings: List[dict], analysis: Dict[str, Any], output_file: str
    ) -> None:
        """Save filtered listings and analysis to JSON file.

        Args:
            listings: Filtered listings
            analysis: Analysis results
            output_file: Output file path
        """
        results = {
            'analysis': analysis,
            'listings': listings,
        }

        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2)

        print(f"\nResults saved to {output_file}")

    def print_summary(self, analysis: Dict[str, Any]) -> None:
        """Print analysis summary to console.

        Args:
            analysis: Analysis results dictionary
        """
        print("\n" + "=" * 60)
        print("ANALYSIS SUMMARY")
        print("=" * 60)
        print(f"Total listings found: {analysis['total_listings']}")
        print(f"Matching criteria: {analysis['matching_listings']}")
        print(f"\nPrice Statistics:")
        print(f"  Average: ${analysis['average_price']:.2f}")
        print(f"  Median: ${analysis['median_price']:.2f}")
        print(f"  Min: ${analysis['min_price']:.2f}")
        print(f"  Max: ${analysis['max_price']:.2f}")
        print(f"  Range: ${analysis['price_range']:.2f}")
        print(f"\nFree shipping: {analysis['free_shipping_count']} listings")
        print(f"\nConditions:")
        for condition, count in analysis['conditions'].items():
            print(f"  {condition}: {count}")
        print("=" * 60)
