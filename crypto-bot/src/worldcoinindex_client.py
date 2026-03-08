"""WorldCoinIndex API client for additional cryptocurrency data."""
import requests
import time
from typing import List, Dict, Optional
from loguru import logger


class WorldCoinIndexClient:
    """Client for WorldCoinIndex API."""
    
    BASE_URL = "https://www.worldcoinindex.com/apiservice"
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize WorldCoinIndex client.
        
        Args:
            api_key: API key (optional for basic endpoints)
        """
        self.api_key = api_key
        self.session = requests.Session()
        self.last_request_time = 0
        self.rate_limit_delay = 1.0  # 1 second between requests
    
    def _rate_limit(self):
        """Implement rate limiting."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit_delay:
            time.sleep(self.rate_limit_delay - elapsed)
        self.last_request_time = time.time()
    
    def _make_request(self, endpoint: str, params: Dict = None) -> Dict:
        """Make API request with error handling.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            
        Returns:
            JSON response as dictionary
        """
        self._rate_limit()
        
        try:
            if params is None:
                params = {}
            
            if self.api_key:
                params['key'] = self.api_key
            
            url = f"{self.BASE_URL}/{endpoint}"
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            return data
        except requests.exceptions.RequestException as e:
            logger.error(f"WorldCoinIndex API error: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error parsing WorldCoinIndex response: {e}")
            return {}
    
    def get_markets(self) -> List[Dict]:
        """Get all available markets/coins.
        
        Returns:
            List of market dictionaries
        """
        try:
            data = self._make_request("getMarkets")
            
            if data and 'Markets' in data:
                markets = data['Markets']
                logger.info(f"Fetched {len(markets)} markets from WorldCoinIndex")
                return markets
            
            return []
        except Exception as e:
            logger.error(f"Error fetching markets: {e}")
            return []
    
    def get_coin_data(self, label: str) -> Optional[Dict]:
        """Get data for a specific coin.
        
        Args:
            label: Coin label/symbol
            
        Returns:
            Coin data dictionary or None
        """
        try:
            params = {'label': label}
            data = self._make_request("ticker", params)
            
            if data and 'Markets' in data and len(data['Markets']) > 0:
                return data['Markets'][0]
            
            return None
        except Exception as e:
            logger.error(f"Error fetching coin data for {label}: {e}")
            return None
    
    def get_top_coins(self, limit: int = 100) -> List[Dict]:
        """Get top coins by market cap.
        
        Args:
            limit: Number of coins to return
            
        Returns:
            List of coin dictionaries
        """
        try:
            markets = self.get_markets()
            
            if not markets:
                return []
            
            # Filter and sort by market cap if available
            valid_markets = []
            for market in markets:
                if 'Label' in market and 'Price_usd' in market:
                    valid_markets.append(market)
            
            # Sort by volume or price as proxy for importance
            if valid_markets and '24h_volume_usd' in valid_markets[0]:
                valid_markets.sort(
                    key=lambda x: float(x.get('24h_volume_usd', 0) or 0),
                    reverse=True
                )
            
            return valid_markets[:limit]
        except Exception as e:
            logger.error(f"Error fetching top coins: {e}")
            return []
    
    def get_gainers(self, limit: int = 20) -> List[Dict]:
        """Get top gaining coins.
        
        Args:
            limit: Number of gainers to return
            
        Returns:
            List of gainer dictionaries
        """
        try:
            markets = self.get_markets()
            
            if not markets:
                return []
            
            # Filter coins with positive 24h change
            gainers = []
            for market in markets:
                if 'Label' in market and 'change_24h' in market:
                    try:
                        change = float(market['change_24h'])
                        if change > 0:
                            gainers.append({
                                'symbol': market['Label'],
                                'price': float(market.get('Price_usd', 0)),
                                'change_24h': change,
                                'volume': float(market.get('24h_volume_usd', 0) or 0)
                            })
                    except (ValueError, TypeError):
                        continue
            
            # Sort by 24h change
            gainers.sort(key=lambda x: x['change_24h'], reverse=True)
            
            logger.info(f"Found {len(gainers)} gainers on WorldCoinIndex")
            return gainers[:limit]
        except Exception as e:
            logger.error(f"Error fetching gainers: {e}")
            return []
    
    def get_losers(self, limit: int = 20) -> List[Dict]:
        """Get top losing coins.
        
        Args:
            limit: Number of losers to return
            
        Returns:
            List of loser dictionaries
        """
        try:
            markets = self.get_markets()
            
            if not markets:
                return []
            
            # Filter coins with negative 24h change
            losers = []
            for market in markets:
                if 'Label' in market and 'change_24h' in market:
                    try:
                        change = float(market['change_24h'])
                        if change < 0:
                            losers.append({
                                'symbol': market['Label'],
                                'price': float(market.get('Price_usd', 0)),
                                'change_24h': change,
                                'volume': float(market.get('24h_volume_usd', 0) or 0)
                            })
                    except (ValueError, TypeError):
                        continue
            
            # Sort by 24h change (most negative first)
            losers.sort(key=lambda x: x['change_24h'])
            
            logger.info(f"Found {len(losers)} losers on WorldCoinIndex")
            return losers[:limit]
        except Exception as e:
            logger.error(f"Error fetching losers: {e}")
            return []
    
    def get_symbols_list(self) -> List[str]:
        """Get list of all available coin symbols.
        
        Returns:
            List of coin symbols
        """
        try:
            markets = self.get_markets()
            symbols = [m['Label'] for m in markets if 'Label' in m]
            return symbols
        except Exception as e:
            logger.error(f"Error fetching symbols list: {e}")
            return []
    
    def compare_with_coinbase(self, coinbase_symbols: List[str]) -> Dict:
        """Compare available coins with Coinbase.
        
        Args:
            coinbase_symbols: List of symbols from Coinbase
            
        Returns:
            Dictionary with comparison data
        """
        try:
            wci_symbols = set(self.get_symbols_list())
            coinbase_set = set(coinbase_symbols)
            
            common = wci_symbols.intersection(coinbase_set)
            wci_only = wci_symbols - coinbase_set
            coinbase_only = coinbase_set - wci_symbols
            
            logger.info(f"WorldCoinIndex vs Coinbase: {len(common)} common, "
                       f"{len(wci_only)} WCI only, {len(coinbase_only)} Coinbase only")
            
            return {
                'common': list(common),
                'wci_exclusive': list(wci_only)[:50],  # Limit for display
                'coinbase_exclusive': list(coinbase_only)[:50],
                'stats': {
                    'total_wci': len(wci_symbols),
                    'total_coinbase': len(coinbase_set),
                    'overlap': len(common)
                }
            }
        except Exception as e:
            logger.error(f"Error comparing sources: {e}")
            return {}
