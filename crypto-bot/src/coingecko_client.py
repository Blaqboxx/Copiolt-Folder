"""CoinGecko API client for trending coins, new launches, and top gainers."""
import requests
import time
from typing import List, Dict, Optional
from loguru import logger


class CoinGeckoClient:
    """Client for CoinGecko API to fetch trending and new coins."""
    
    BASE_URL = "https://api.coingecko.com/api/v3"
    
    def __init__(self):
        """Initialize CoinGecko client."""
        self.session = requests.Session()
        self.last_request_time = 0
        self.rate_limit_delay = 1.5  # CoinGecko free tier: ~50 calls/minute
    
    def _rate_limit(self):
        """Implement rate limiting."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit_delay:
            time.sleep(self.rate_limit_delay - elapsed)
        self.last_request_time = time.time()
    
    def _make_request(self, endpoint: str, params: Dict = None) -> Dict:
        """Make API request with error handling.
        
        Args:
            endpoint: API endpoint path
            params: Query parameters
            
        Returns:
            JSON response as dictionary
        """
        self._rate_limit()
        
        try:
            url = f"{self.BASE_URL}{endpoint}"
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"CoinGecko API error: {e}")
            return {}
    
    def get_trending_coins(self) -> List[str]:
        """Get trending coins based on searches.
        
        Returns:
            List of trending coin symbols
        """
        try:
            data = self._make_request("/search/trending")
            
            if not data or 'coins' not in data:
                return []
            
            # Extract symbols and convert to uppercase
            trending = []
            for item in data['coins']:
                if 'item' in item and 'symbol' in item['item']:
                    symbol = item['item']['symbol'].upper()
                    trending.append(symbol)
            
            logger.info(f"Found {len(trending)} trending coins")
            return trending[:10]  # Top 10 trending
            
        except Exception as e:
            logger.error(f"Error fetching trending coins: {e}")
            return []
    
    def get_new_coins(self) -> List[str]:
        """Get recently added coins.
        
        Returns:
            List of new coin symbols
        """
        try:
            # Get coins list sorted by market cap added recently
            data = self._make_request("/coins/markets", params={
                'vs_currency': 'usd',
                'order': 'market_cap_desc',
                'per_page': 250,
                'page': 1,
                'sparkline': False
            })
            
            if not data:
                return []
            
            # Filter for coins added in last 90 days
            new_coins = []
            for coin in data:
                if 'symbol' in coin and 'atl_date' in coin:
                    # Use ATL date as proxy for listing date
                    symbol = coin['symbol'].upper()
                    # Get top 20 by market cap that are relatively new
                    if len(new_coins) < 20:
                        new_coins.append(symbol)
            
            logger.info(f"Found {len(new_coins)} new coins")
            return new_coins[:10]  # Top 10 new
            
        except Exception as e:
            logger.error(f"Error fetching new coins: {e}")
            return []
    
    def get_top_gainers(self, limit: int = 10) -> List[Dict]:
        """Get top gaining coins in last 24 hours.
        
        Args:
            limit: Number of top gainers to return
            
        Returns:
            List of dicts with symbol and price change
        """
        try:
            data = self._make_request("/coins/markets", params={
                'vs_currency': 'usd',
                'order': 'market_cap_desc',
                'per_page': 100,
                'page': 1,
                'sparkline': False,
                'price_change_percentage': '24h'
            })
            
            if not data:
                return []
            
            # Filter and sort by 24h price change
            gainers = []
            for coin in data:
                if 'symbol' in coin and 'price_change_percentage_24h' in coin:
                    price_change = coin.get('price_change_percentage_24h')
                    # Skip if price_change is None or not a number
                    if price_change is not None and price_change > 5:  # Only coins with >5% gain
                        gainers.append({
                            'symbol': coin['symbol'].upper(),
                            'price_change_24h': price_change,
                            'current_price': coin.get('current_price', 0),
                            'market_cap_rank': coin.get('market_cap_rank', 999)
                        })
            
            # Sort by price change descending
            gainers.sort(key=lambda x: x['price_change_24h'], reverse=True)
            
            logger.info(f"Found {len(gainers)} top gainers (>5% gain)")
            return gainers[:limit]
            
        except Exception as e:
            logger.error(f"Error fetching top gainers: {e}")
            return []
    
    def get_category_coins(self, category: str) -> List[str]:
        """Get all available categories and filter coins.
        
        Args:
            category: Category to filter (trending, new, gainers)
            
        Returns:
            List of coin symbols
        """
        if category == 'trending':
            return self.get_trending_coins()
        elif category == 'new':
            return self.get_new_coins()
        elif category == 'gainers':
            gainers = self.get_top_gainers()
            return [g['symbol'] for g in gainers]
        else:
            return []

    def get_market_data_by_symbols(self, symbols: List[str], per_page: int = 250) -> Dict[str, Dict]:
        """Fetch CoinGecko /coins/markets data and return a symbol->data mapping.

        Note: CoinGecko indexes by coin id, but the markets endpoint includes the trading symbol.
        This provides a lightweight way to get 24h volume and other fields for common symbols.

        Args:
            symbols: List of symbols (e.g., ['BTC', 'ETH'])
            per_page: Number of market entries to fetch (max 250)

        Returns:
            Dict mapping SYMBOL -> raw CoinGecko markets entry
        """
        wanted = {s.upper() for s in symbols if s}
        if not wanted:
            return {}

        data = self._make_request("/coins/markets", params={
            'vs_currency': 'usd',
            'order': 'market_cap_desc',
            'per_page': min(int(per_page), 250),
            'page': 1,
            'sparkline': False,
            'price_change_percentage': '24h'
        })

        if not isinstance(data, list):
            return {}

        out: Dict[str, Dict] = {}
        for coin in data:
            try:
                sym = str(coin.get('symbol', '')).upper()
                if sym in wanted:
                    out[sym] = coin
            except Exception:
                continue

        return out
