"""Utilities for combining and analyzing data from multiple platforms."""

import json
from pathlib import Path
from typing import List, Dict, Any, Union
import pandas as pd


class MultiPlatformDataset:
    """Class for combining and analyzing data from eBay and Reverb."""

    def __init__(self):
        """Initialize the dataset."""
        self.listings = []
        self.dataframe = None

    def load_from_json(self, file_path: Union[str, Path]) -> int:
        """Load listings from a JSON file.

        Args:
            file_path: Path to JSON file containing listings

        Returns:
            Number of listings loaded
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Handle different JSON structures
        if isinstance(data, dict):
            if 'listings' in data:
                new_listings = data['listings']
            elif 'results' in data:
                new_listings = data['results']
            else:
                new_listings = [data]
        elif isinstance(data, list):
            new_listings = data
        else:
            raise ValueError(f"Unexpected JSON structure in {file_path}")

        # Ensure all listings have a platform field
        for listing in new_listings:
            if 'platform' not in listing:
                # Try to infer from link if not present
                if 'link' in listing:
                    if 'ebay.com' in listing['link']:
                        listing['platform'] = 'eBay'
                    elif 'reverb.com' in listing['link']:
                        listing['platform'] = 'Reverb'
                    else:
                        listing['platform'] = 'Unknown'
                else:
                    listing['platform'] = 'Unknown'

        self.listings.extend(new_listings)
        return len(new_listings)

    def load_multiple(self, file_paths: List[Union[str, Path]]) -> Dict[str, int]:
        """Load listings from multiple JSON files.

        Args:
            file_paths: List of paths to JSON files

        Returns:
            Dictionary mapping file paths to number of listings loaded
        """
        results = {}
        for file_path in file_paths:
            count = self.load_from_json(file_path)
            results[str(file_path)] = count
            print(f"Loaded {count} listings from {file_path}")

        return results

    def to_dataframe(self) -> pd.DataFrame:
        """Convert listings to a pandas DataFrame.

        Returns:
            DataFrame with all listings
        """
        if not self.listings:
            return pd.DataFrame()

        self.dataframe = pd.DataFrame(self.listings)

        # Ensure platform column exists
        if 'platform' not in self.dataframe.columns:
            self.dataframe['platform'] = 'Unknown'

        # Convert price to numeric if it exists
        if 'price' in self.dataframe.columns:
            self.dataframe['price'] = pd.to_numeric(self.dataframe['price'], errors='coerce')

        return self.dataframe

    def get_platform_summary(self) -> pd.DataFrame:
        """Get summary statistics by platform.

        Returns:
            DataFrame with statistics by platform
        """
        if self.dataframe is None:
            self.to_dataframe()

        if self.dataframe.empty:
            return pd.DataFrame()

        summary = self.dataframe.groupby('platform').agg({
            'title': 'count',
            'price': ['mean', 'median', 'min', 'max', 'std']
        }).round(2)

        summary.columns = ['count', 'avg_price', 'median_price', 'min_price', 'max_price', 'std_price']
        return summary

    def get_condition_breakdown(self) -> pd.DataFrame:
        """Get condition breakdown by platform.

        Returns:
            DataFrame with condition counts by platform
        """
        if self.dataframe is None:
            self.to_dataframe()

        if self.dataframe.empty or 'condition' not in self.dataframe.columns:
            return pd.DataFrame()

        return pd.crosstab(
            self.dataframe['platform'],
            self.dataframe['condition'],
            margins=True
        )

    def filter_by_platform(self, platform: str) -> pd.DataFrame:
        """Filter listings by platform.

        Args:
            platform: Platform name ('eBay' or 'Reverb')

        Returns:
            DataFrame with listings from specified platform
        """
        if self.dataframe is None:
            self.to_dataframe()

        return self.dataframe[self.dataframe['platform'] == platform]

    def filter_by_price_range(self, min_price: float = None, max_price: float = None) -> pd.DataFrame:
        """Filter listings by price range.

        Args:
            min_price: Minimum price (inclusive)
            max_price: Maximum price (inclusive)

        Returns:
            DataFrame with filtered listings
        """
        if self.dataframe is None:
            self.to_dataframe()

        df = self.dataframe.copy()

        if 'price' not in df.columns:
            return df

        if min_price is not None:
            df = df[df['price'] >= min_price]
        if max_price is not None:
            df = df[df['price'] <= max_price]

        return df

    def export_to_csv(self, output_path: Union[str, Path], include_columns: List[str] = None) -> None:
        """Export combined dataset to CSV.

        Args:
            output_path: Path for output CSV file
            include_columns: List of columns to include (None = all columns)
        """
        if self.dataframe is None:
            self.to_dataframe()

        if self.dataframe.empty:
            print("No data to export")
            return

        df = self.dataframe
        if include_columns:
            available_columns = [col for col in include_columns if col in df.columns]
            df = df[available_columns]

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        df.to_csv(output_path, index=False)
        print(f"Exported {len(df)} listings to {output_path}")

    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics for the combined dataset.

        Returns:
            Dictionary with various statistics
        """
        if self.dataframe is None:
            self.to_dataframe()

        if self.dataframe.empty:
            return {}

        stats = {
            'total_listings': len(self.dataframe),
            'platforms': self.dataframe['platform'].value_counts().to_dict(),
        }

        if 'price' in self.dataframe.columns:
            price_data = self.dataframe['price'].dropna()
            if len(price_data) > 0:
                stats['price_stats'] = {
                    'mean': float(price_data.mean()),
                    'median': float(price_data.median()),
                    'min': float(price_data.min()),
                    'max': float(price_data.max()),
                    'std': float(price_data.std()),
                }

        if 'condition' in self.dataframe.columns:
            stats['conditions'] = self.dataframe['condition'].value_counts().to_dict()

        if 'free_shipping' in self.dataframe.columns:
            stats['free_shipping_count'] = int(self.dataframe['free_shipping'].sum())

        return stats

    def print_summary(self) -> None:
        """Print a formatted summary of the dataset."""
        stats = self.get_statistics()

        print("\n" + "=" * 70)
        print("MULTI-PLATFORM DATASET SUMMARY")
        print("=" * 70)
        print(f"\nTotal listings: {stats.get('total_listings', 0)}")

        if 'platforms' in stats:
            print("\nPlatform breakdown:")
            for platform, count in stats['platforms'].items():
                print(f"  {platform}: {count} listings")

        if 'price_stats' in stats:
            price = stats['price_stats']
            print(f"\nPrice statistics:")
            print(f"  Mean: ${price['mean']:.2f}")
            print(f"  Median: ${price['median']:.2f}")
            print(f"  Min: ${price['min']:.2f}")
            print(f"  Max: ${price['max']:.2f}")
            print(f"  Std Dev: ${price['std']:.2f}")

        if 'conditions' in stats:
            print(f"\nCondition breakdown:")
            for condition, count in sorted(stats['conditions'].items(), key=lambda x: x[1], reverse=True):
                print(f"  {condition}: {count}")

        if 'free_shipping_count' in stats:
            print(f"\nFree shipping: {stats['free_shipping_count']} listings")

        print("=" * 70)

        # Print platform comparison table
        platform_summary = self.get_platform_summary()
        if not platform_summary.empty:
            print("\nPlatform Comparison:")
            print(platform_summary.to_string())
            print("=" * 70)


def combine_datasets(file_paths: List[Union[str, Path]], output_csv: str = None) -> MultiPlatformDataset:
    """Convenience function to combine multiple datasets.

    Args:
        file_paths: List of JSON file paths
        output_csv: Optional path to export combined CSV

    Returns:
        MultiPlatformDataset object with combined data
    """
    dataset = MultiPlatformDataset()
    dataset.load_multiple(file_paths)
    dataset.to_dataframe()
    dataset.print_summary()

    if output_csv:
        dataset.export_to_csv(output_csv)

    return dataset
