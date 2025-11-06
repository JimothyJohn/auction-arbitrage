"""LLM-based analysis using Google Gemini API."""

import logging
import os
from typing import Any, Dict, List, Optional

from google import genai
from tenacity import retry, stop_after_attempt, wait_exponential


logger = logging.getLogger(__name__)

# Model configuration
MODEL = "gemini-2.0-flash-exp"


class LLMAnalyzer:
    """Analyzer using Gemini API for intelligent insights."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize the LLM analyzer.

        Args:
            api_key: Gemini API key (or set GEMINI_API_KEY env var)
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if self.api_key:
            self.client = genai.Client(api_key=self.api_key)
        else:
            self.client = None

    def is_configured(self) -> bool:
        """Check if API key is configured."""
        return self.client is not None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    def analyze_listings(
        self, listings: List[dict], analysis: Dict, search_query: str = ""
    ) -> str:
        """Generate insights about the instrument listings using Gemini.

        Args:
            listings: List of listing dictionaries
            analysis: Analysis statistics (already parsed - DON'T reparse)
            search_query: The original search query

        Returns:
            LLM-generated insights as markdown text
        """
        if not self.is_configured():
            return "⚠️ Gemini API not configured. Set GEMINI_API_KEY environment variable."

        # Build context focused on instrument details
        context = self._build_instrument_context(listings, search_query)

        # Create prompt focused on instrument analysis, not data parsing
        prompt = f"""You are an expert in musical instruments, specifically focused on evaluating quality, value, and condition.

I've collected sold eBay listings for: "{search_query}"

Below are the listings with their descriptions, conditions, and details. The prices and dates are already parsed - focus on analyzing the INSTRUMENTS themselves.

{context}

Please provide expert insights on:

1. **Quality Assessment**: Evaluate the quality/condition of these instruments based on descriptions
2. **Value Analysis**: Which listings represent good deals vs. overpriced given the described condition?
3. **Red Flags**: Any concerning descriptions, missing details, or potential issues to watch for?
4. **Best Picks**: Highlight 2-3 specific listings that seem like the best values with reasoning
5. **Buying Advice**: What should a buyer specifically look for in these listings? What questions should they ask sellers?

Focus on the actual instruments and their conditions, not the data parsing. Be specific and reference actual listings.
"""

        try:
            response = self.client.models.generate_content(
                model=MODEL,
                contents=prompt,
            )

            logger.debug(f"Gemini response: {response!r}")
            return response.text
        except Exception as e:
            logger.error(f"Error generating analysis: {e}")
            return f"❌ Error generating analysis: {str(e)}"

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    def analyze_single_listing(self, listing: dict) -> str:
        """Analyze a single listing in detail.

        Args:
            listing: Single listing dictionary with deep scraped data

        Returns:
            Detailed analysis of this specific instrument
        """
        if not self.is_configured():
            return "⚠️ Gemini API not configured."

        # Build detailed context for single listing
        context_parts = []

        context_parts.append(f"**Title:** {listing.get('title', 'Unknown')}")
        context_parts.append(f"**Price:** ${listing.get('price', 0):.2f}")
        context_parts.append(f"**Condition:** {listing.get('condition', 'Unknown')}")

        if listing.get('brand'):
            context_parts.append(f"**Brand:** {listing['brand']}")
        if listing.get('model'):
            context_parts.append(f"**Model:** {listing['model']}")

        if listing.get('description'):
            context_parts.append(f"\n**Full Description:**\n{listing['description'][:2000]}")

        if listing.get('item_specifics'):
            context_parts.append(f"\n**Item Specifics:**")
            for key, value in listing['item_specifics'].items():
                context_parts.append(f"- {key}: {value}")

        if listing.get('seller'):
            context_parts.append(f"\n**Seller:** {listing['seller']}")
        if listing.get('seller_feedback'):
            context_parts.append(f"**Seller Feedback:** {listing['seller_feedback']}")

        context = "\n".join(context_parts)

        prompt = f"""You are an expert in evaluating musical instruments for purchase.

Analyze this specific instrument listing:

{context}

Provide a detailed assessment:

1. **Instrument Quality**: Based on the description and details, what's your assessment of this instrument's quality and condition?
2. **Value Proposition**: Is this fairly priced given the condition and specs?
3. **Concerns**: Any red flags or concerns from the description?
4. **Questions to Ask**: What specific questions should a buyer ask the seller?
5. **Overall Recommendation**: Would you recommend this listing? Why or why not?

Be specific and reference details from the listing.
"""

        try:
            response = self.client.models.generate_content(
                model=MODEL,
                contents=prompt,
            )

            logger.debug(f"Single listing analysis response: {response!r}")
            return response.text
        except Exception as e:
            logger.error(f"Error analyzing single listing: {e}")
            return f"❌ Error: {str(e)}"

    def _build_instrument_context(
        self, listings: List[dict], search_query: str
    ) -> str:
        """Build context focused on instrument details and descriptions.

        Args:
            listings: List of listing dictionaries
            search_query: The search query

        Returns:
            Formatted context string with instrument details
        """
        context_parts = []

        if not listings:
            return "No listings available for analysis."

        # Take top 10 listings with most detail (prefer deep scraped)
        detailed_listings = sorted(
            listings,
            key=lambda x: len(x.get('description', '')) + len(str(x.get('item_specifics', {}))),
            reverse=True
        )[:10]

        for i, listing in enumerate(detailed_listings, 1):
            parts = [f"\n## Listing {i}: {listing.get('title', 'Unknown')}"]
            parts.append(f"**Price:** ${listing.get('price', 0):.2f}")
            parts.append(f"**Condition:** {listing.get('condition', 'Unknown')}")

            # Add brand/model if available
            if listing.get('brand'):
                parts.append(f"**Brand:** {listing['brand']}")
            if listing.get('model'):
                parts.append(f"**Model:** {listing['model']}")

            # Add description (truncated)
            if listing.get('description'):
                desc = listing['description'][:500]
                parts.append(f"\n**Description:** {desc}...")

            # Add item specifics
            if listing.get('item_specifics'):
                parts.append(f"\n**Specifications:**")
                for key, value in list(listing['item_specifics'].items())[:8]:
                    parts.append(f"- {key}: {value}")

            # Add seller info
            if listing.get('seller'):
                parts.append(f"\n**Seller:** {listing['seller']}")
                if listing.get('seller_feedback'):
                    parts.append(f"**Feedback:** {listing['seller_feedback']}")

            # Add shipping
            if listing.get('free_shipping'):
                parts.append(f"**Shipping:** Free")
            elif listing.get('shipping'):
                parts.append(f"**Shipping:** {listing['shipping']}")

            # Add bids/sold info
            if listing.get('bids'):
                parts.append(f"**Bids:** {listing['bids']}")
            if listing.get('sold_date'):
                parts.append(f"**Sold:** {listing['sold_date']}")

            # Add link
            if listing.get('link'):
                parts.append(f"**Link:** {listing['link']}")

            context_parts.append("\n".join(parts))
            context_parts.append("\n" + "-" * 80)

        return "\n".join(context_parts)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    def analyze_listings_batch(self, listings: List[dict]) -> List[str]:
        """Analyze multiple listings in batch and return individual analyses.

        Args:
            listings: List of listing dictionaries

        Returns:
            List of analysis strings, one per listing (matching length)
        """
        if not self.is_configured():
            return ["⚠️ Gemini API not configured."] * len(listings)

        if not listings:
            return []

        # Build a compact summary of all listings for the prompt
        listings_summary = []
        for idx, listing in enumerate(listings, 1):
            summary = f"{idx}. {listing.get('title', 'Unknown')} - ${listing.get('price', 0):.2f} - {listing.get('condition', 'Unknown')}"
            if listing.get('description'):
                summary += f" | Desc: {listing['description'][:200]}..."
            if listing.get('brand'):
                summary += f" | Brand: {listing['brand']}"
            if listing.get('model'):
                summary += f" | Model: {listing['model']}"
            listings_summary.append(summary)

        listings_text = "\n".join(listings_summary)

        prompt = f"""You are an expert in musical instruments. Analyze each of these {len(listings)} instrument listings and provide a brief assessment for each one.

LISTINGS:
{listings_text}

For each listing, provide a concise 2-3 sentence analysis covering:
- Quality/condition assessment
- Value for money
- Any concerns or highlights

Format your response as a numbered list matching the input (1, 2, 3, etc.), with each analysis on its own section.

Example format:
1. [Analysis for listing 1]

2. [Analysis for listing 2]

3. [Analysis for listing 3]
"""

        try:
            response = self.client.models.generate_content(
                model=MODEL,
                contents=prompt,
            )

            logger.debug(f"Batch analysis response: {response!r}")

            # Parse the response into individual analyses
            full_text = response.text

            # Split by numbered sections
            import re
            sections = re.split(r'\n\d+\.\s+', full_text)
            # Remove empty first section if exists
            sections = [s.strip() for s in sections if s.strip()]

            # Ensure we have the right number of analyses
            if len(sections) < len(listings):
                # Pad with generic message
                sections.extend([f"Analysis not available for listing {i}"
                               for i in range(len(sections) + 1, len(listings) + 1)])
            elif len(sections) > len(listings):
                # Trim excess
                sections = sections[:len(listings)]

            return sections

        except Exception as e:
            logger.error(f"Error in batch analysis: {e}")
            return [f"❌ Analysis error: {str(e)}"] * len(listings)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    def generate_summary(
        self, listings: List[dict], analysis: Dict, search_query: str = ""
    ) -> str:
        """Generate a brief summary suitable for notifications.

        Args:
            listings: List of listing dictionaries
            analysis: Analysis statistics
            search_query: The original search query

        Returns:
            Brief summary text
        """
        if not self.is_configured():
            return "API not configured"

        prompt = f"""Summarize this eBay search result in 2-3 sentences:

Query: "{search_query}"
Listings found: {analysis.get('total_listings', 0)}
Average price: ${analysis.get('average_price', 0):.2f}
Price range: ${analysis.get('min_price', 0):.2f} - ${analysis.get('max_price', 0):.2f}

Be concise and highlight the most important insight."""

        try:
            response = self.client.models.generate_content(
                model=MODEL,
                contents=prompt,
            )

            logger.debug(f"Summary response: {response!r}")
            return response.text.strip()
        except Exception as e:
            logger.error(f"Error generating summary: {e}")
            return f"Error: {str(e)}"

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    def analyze_arbitrage_opportunities(self, listings: List[dict]) -> List[dict]:
        """Analyze listings for potential arbitrage opportunities.

        Looks for:
        - Low-rank/inexperienced sellers
        - Vague or ambiguous descriptions
        - Potential undervaluation
        - Resale opportunity with better listing

        Args:
            listings: List of listing dictionaries

        Returns:
            List of dictionaries with arbitrage analysis for each listing
        """
        if not self.is_configured():
            return [{"error": "API not configured"}] * len(listings)

        if not listings:
            return []

        # Build listing info for LLM
        listings_data = []
        for idx, listing in enumerate(listings, 1):
            data = {
                "index": idx,
                "title": listing.get("title", ""),
                "price": listing.get("price", 0),
                "condition": listing.get("condition", "Unknown"),
                "description": listing.get("description", "")[:1500] if listing.get("description") else "",
                "seller": listing.get("seller", "Unknown"),
                "seller_feedback": listing.get("seller_feedback", "Unknown"),
                "seller_rating": listing.get("seller_rating", "Unknown"),
                "item_specifics": listing.get("item_specifics", {}),
            }
            listings_data.append(data)

        prompt = f"""You are an expert at identifying undervalued items and arbitrage opportunities in musical instrument listings.

For each listing below, analyze for arbitrage potential based on:

1. **Seller Experience**:
   - Low feedback count (< 50)
   - Low rating (< 95%)
   - Generic/inexperienced seller patterns

2. **Description Quality**:
   - Vague or minimal description
   - Missing key details (serial number, year, condition specifics)
   - Poor photos or presentation implied
   - Ambiguous condition statements

3. **Undervaluation Indicators**:
   - Price significantly below market value for the model
   - Seller doesn't know what they have
   - Listed in wrong category or with poor keywords
   - "Estate sale", "inherited", "don't know much about it"

4. **Resale Potential**:
   - Could be cleaned, serviced, or repaired
   - Better photos and description would increase value
   - Proper authentication/documentation would help
   - Known desirable model underpriced

LISTINGS ({len(listings_data)} total):
{chr(10).join([
    f"{d['index']}. {d['title']}\n"
    f"   Price: ${d['price']:.2f} | Condition: {d['condition']}\n"
    f"   Seller: {d['seller']} | Feedback: {d['seller_feedback']} | Rating: {d['seller_rating']}\n" +
    (f"   Description: {d['description'][:300]}...\n" if d['description'] else "   Description: [None]\n") +
    (f"   Specifics: {str(d['item_specifics'])[:200]}...\n" if d['item_specifics'] else "")
    for d in listings_data
])}

Return a JSON array with {len(listings_data)} objects, one per listing, in the same order.

For each listing, provide:
- arbitrage_score: 0-100 (100 = highest opportunity)
- seller_experience: "experienced" | "moderate" | "inexperienced" | "unknown"
- description_quality: "detailed" | "adequate" | "vague" | "minimal"
- undervaluation_likely: true/false
- resale_potential: "high" | "medium" | "low" | "unknown"
- estimated_market_low: Estimated low market value in dollars (number)
- estimated_market_high: Estimated high market value in dollars (number)
- bid_ask_spread: Difference between current price and market value (e.g., "$500-1000 below market")
- red_flags: List of concerning issues (e.g., "No serial number", "Vague condition")
- opportunity_notes: Brief explanation including pricing analysis and market context

Example:
[
  {{
    "arbitrage_score": 85,
    "seller_experience": "inexperienced",
    "description_quality": "vague",
    "undervaluation_likely": true,
    "resale_potential": "high",
    "estimated_market_low": 3500,
    "estimated_market_high": 5000,
    "bid_ask_spread": "$1500-3000 below market",
    "red_flags": ["No serial number mentioned", "Very brief description", "Low seller feedback (12)", "Estate sale mention"],
    "opportunity_notes": "Vintage Selmer Mark VI listed at $2000 by inexperienced seller (12 feedback). Market value $3500-5000. Could resell with proper documentation and cleaning for significant profit."
  }},
  {{
    "arbitrage_score": 20,
    "seller_experience": "experienced",
    "description_quality": "detailed",
    "undervaluation_likely": false,
    "resale_potential": "low",
    "estimated_market_low": 1800,
    "estimated_market_high": 2200,
    "bid_ask_spread": "At market value",
    "red_flags": [],
    "opportunity_notes": "Experienced seller (5000+ feedback, 99.8%) with detailed listing at fair market pricing ($1800-2200 range). No arbitrage opportunity."
  }}
]"""

        try:
            response = self.client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                },
            )

            logger.debug(f"Arbitrage analysis response: {response!r}")

            # Parse JSON response
            import json
            arbitrage_data = json.loads(response.text)

            # Ensure we have the right number of results
            if len(arbitrage_data) < len(listings):
                for i in range(len(arbitrage_data), len(listings)):
                    arbitrage_data.append({
                        "arbitrage_score": 0,
                        "seller_experience": "unknown",
                        "description_quality": "unknown",
                        "undervaluation_likely": False,
                        "resale_potential": "unknown",
                        "red_flags": [],
                        "opportunity_notes": "Analysis not available",
                    })
            elif len(arbitrage_data) > len(listings):
                arbitrage_data = arbitrage_data[:len(listings)]

            return arbitrage_data

        except Exception as e:
            logger.error(f"Error analyzing arbitrage opportunities: {e}")
            return [{
                "arbitrage_score": 0,
                "seller_experience": "unknown",
                "description_quality": "unknown",
                "undervaluation_likely": False,
                "resale_potential": "unknown",
                "red_flags": ["Analysis failed"],
                "opportunity_notes": f"Error: {str(e)}",
            }] * len(listings)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
    )
    def extract_structured_data(self, listings: List[dict]) -> List[dict]:
        """Extract structured data from listing titles and descriptions.

        Args:
            listings: List of listing dictionaries

        Returns:
            List of dictionaries with extracted fields (manufacturer, year, model, condition, etc.)
        """
        if not self.is_configured():
            return [{"error": "API not configured"}] * len(listings)

        if not listings:
            return []

        # Build compact listing info for LLM
        listings_data = []
        for idx, listing in enumerate(listings, 1):
            data = {
                "index": idx,
                "title": listing.get("title", ""),
                "listed_condition": listing.get("condition", ""),
                "description": listing.get("description", "")[:1000] if listing.get("description") else "",
            }
            listings_data.append(data)

        prompt = f"""You are extracting structured data from musical instrument listings.
For each listing below, extract these fields in JSON format:
- manufacturer: Brand/maker name (e.g., "Selmer", "Yamaha", "Conn")
- model: Specific model name/number
- year: Year of manufacture (extract from description, or "Unknown")
- condition: Detailed condition assessment based on description (not just the eBay listing condition)
- material: Primary material if mentioned (e.g., "Brass", "Lacquer", "Silver plated")
- serial_number: Serial number if mentioned
- includes_case: true/false if case is included
- finish: Finish type if mentioned (e.g., "Gold lacquer", "Silver plate", "Raw brass")

LISTINGS ({len(listings_data)} total):
{chr(10).join([f"{d['index']}. Title: {d['title']}" +
               (f" | Listed as: {d['listed_condition']}" if d['listed_condition'] else "") +
               (f" | Desc: {d['description'][:300]}..." if d['description'] else "")
               for d in listings_data])}

Return a JSON array with {len(listings_data)} objects, one per listing, in the same order.
For missing information, use "Unknown" or false as appropriate.
Be concise but accurate. Extract only what's clearly stated.

Example format:
[
  {{"manufacturer": "Selmer", "model": "Mark VI", "year": "1965", "condition": "Good playing condition, some wear", "material": "Brass", "serial_number": "123456", "includes_case": true, "finish": "Gold lacquer"}},
  {{"manufacturer": "Yamaha", "model": "YAS-23", "year": "Unknown", "condition": "Excellent", "material": "Brass", "serial_number": "Unknown", "includes_case": false, "finish": "Clear lacquer"}}
]"""

        try:
            response = self.client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                },
            )

            logger.debug(f"Structured data extraction response: {response!r}")

            # Parse JSON response
            import json
            extracted_data = json.loads(response.text)

            # Ensure we have the right number of results
            if len(extracted_data) < len(listings):
                # Pad with empty data
                for i in range(len(extracted_data), len(listings)):
                    extracted_data.append({
                        "manufacturer": "Unknown",
                        "model": "Unknown",
                        "year": "Unknown",
                        "condition": "Unknown",
                        "material": "Unknown",
                        "serial_number": "Unknown",
                        "includes_case": False,
                        "finish": "Unknown",
                    })
            elif len(extracted_data) > len(listings):
                # Trim excess
                extracted_data = extracted_data[:len(listings)]

            return extracted_data

        except Exception as e:
            logger.error(f"Error extracting structured data: {e}")
            # Return empty data for all listings
            return [{
                "manufacturer": "Error",
                "model": f"Extraction failed: {str(e)}",
                "year": "Unknown",
                "condition": "Unknown",
                "material": "Unknown",
                "serial_number": "Unknown",
                "includes_case": False,
                "finish": "Unknown",
            }] * len(listings)
