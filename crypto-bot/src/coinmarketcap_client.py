"""CoinMarketCap API client for cryptocurrency data."""
import requests
import time
from typing import List, Dict, Optional
from loguru import logger


class CoinMarketCapClient:
    """Client for CoinMarketCap API."""
    
    BASE_URL = "https://pro-api.coinmarketcap.com/v1"
    SANDBOX_URL = "https://sandbox-api.coinmarketcap.com/v1"
    
    def __init__(self, api_key: Optional[str] = None, use_sandbox: bool = False):
        """Initialize CoinMarketCap client.
        
        Args:
            api_key: CoinMarketCap API key
            use_sandbox: Use sandbox environment for testing
        """
        self.api_key = api_key
        self.base_url = self.SANDBOX_URL if use_sandbox else self.BASE_URL
        self.session = requests.Session()
        self.session.headers.update({
            'Accepts': 'application/json',
            'X-CMC_PRO_API_KEY': api_key or '',
        })
        self.last_request_time = 0
        self.rate_limit_delay = 1.0  # Free tier: ~30 calls/day, ~1/minute
    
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
            JSON response data
        """
        self._rate_limit()
        
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.get(url, params=params, timeout=10)

            if response.status_code == 401:
                logger.error("CoinMarketCap API unauthorized (401). Check that COINMARKETCAP_API_KEY is valid.")
                return {}
            if response.status_code == 403:
                logger.error(
                    "CoinMarketCap API forbidden (403). Your plan/key may not have access to this endpoint, "
                    "or the key may be IP-restricted."
                )
                return {}
            if response.status_code == 429:
                logger.warning("CoinMarketCap API rate-limited (429). Slowing down requests.")
                # Increase delay for the remainder of this run.
                self.rate_limit_delay = max(self.rate_limit_delay, 60.0)
                return {}

            response.raise_for_status()
            
            data = response.json()
            
            if data.get('status', {}).get('error_code') != 0:
                error_msg = data.get('status', {}).get('error_message', 'Unknown error')
                logger.error(f"CoinMarketCap API error: {error_msg}")
                return {}
            
            return data.get('data', {})
        except requests.exceptions.RequestException as e:
            logger.error(f"CoinMarketCap API request error: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error parsing CoinMarketCap response: {e}")
            return {}
    
    def get_listings_latest(self, limit: int = 100, convert: str = 'USD') -> List[Dict]:
        """Get latest cryptocurrency listings.
        
        Args:
            limit: Number of results (max 5000)
            convert: Currency to convert to
            
        Returns:
            List of cryptocurrency data
        """
        try:
            params = {
                'start': '1',
                'limit': str(limit),
                'convert': convert,
                'sort': 'market_cap',
                'sort_dir': 'desc'
            }
            
            data = self._make_request('/cryptocurrency/listings/latest', params)
            
            if isinstance(data, list):
                logger.info(f"Fetched {len(data)} listings from CoinMarketCap")
                return data
            
            return []
        except Exception as e:
            logger.error(f"Error fetching listings: {e}")
            return []
    
    def get_trending(self, limit: int = 10) -> List[Dict]:
        """Get trending cryptocurrencies.
        
        Args:
            limit: Number of results
            
        Returns:
            List of trending coins
        """
        try:
            params = {
                'limit': str(limit),
                'convert': 'USD'
            }
            
            data = self._make_request('/cryptocurrency/trending/latest', params)
            
            if isinstance(data, list):
                logger.info(f"Fetched {len(data)} trending coins from CoinMarketCap")
                return data
            
            return []
        except Exception as e:
            logger.error(f"Error fetching trending: {e}")
            return []
    
    def get_gainers_losers(self, limit: int = 10, time_period: str = '24h') -> Dict:
        """Get top gainers and losers.
        
        Args:
            limit: Number of results per category
            time_period: Time period ('24h', '7d', '30d')
            
        Returns:
            Dictionary with gainers and losers lists
        """
        try:
            params = {
                'limit': str(limit),
                'convert': 'USD',
                'time_period': time_period,
                'sort': 'percent_change_24h',
                'sort_dir': 'desc'
            }
            
            data = self._make_request('/cryptocurrency/trending/gainers-losers', params)
            
            result = {
                'gainers': [],
                'losers': []
            }
            
            if isinstance(data, dict):
                result['gainers'] = data.get('gainers', [])
                result['losers'] = data.get('losers', [])
                
                logger.info(f"Fetched {len(result['gainers'])} gainers and "
                          f"{len(result['losers'])} losers from CoinMarketCap")
            
            return result
        except Exception as e:
            logger.error(f"Error fetching gainers/losers: {e}")
            return {'gainers': [], 'losers': []}
    
    def get_top_gainers(self, limit: int = 20) -> List[Dict]:
        """Get top gaining cryptocurrencies.
        
        Args:
            limit: Number of gainers to return
            
        Returns:
            List of gainer dictionaries
        """
        try:
            listings = self.get_listings_latest(limit=100)
            
            if not listings:
                return []
            
            # Filter and sort by 24h percent change
            gainers = []
            for coin in listings:
                try:
                    quote = coin.get('quote', {}).get('USD', {})
                    percent_change = quote.get('percent_change_24h')
                    
                    if percent_change and percent_change > 5:  # Only >5% gains
                        gainers.append({
                            'symbol': coin.get('symbol'),
                            'name': coin.get('name'),
                            'price': quote.get('price', 0),
                            'change_24h': percent_change,
                            'volume_24h': quote.get('volume_24h', 0),
                            'market_cap': quote.get('market_cap', 0),
                            'rank': coin.get('cmc_rank')
                        })
                except (KeyError, TypeError):
                    continue
            
            # Sort by percent change descending
            gainers.sort(key=lambda x: x['change_24h'], reverse=True)
            
            logger.info(f"Found {len(gainers)} gainers from CoinMarketCap")
            return gainers[:limit]
        except Exception as e:
            logger.error(f"Error processing top gainers: {e}")
            return []
    
    def get_new_listings(self, limit: int = 20) -> List[Dict]:
        """Get recently added cryptocurrencies.
        
        Args:
            limit: Number of results
            
        Returns:
            List of new listings
        """
        try:
            params = {
                'start': '1',
                'limit': str(limit),
                'convert': 'USD',
                'sort': 'date_added',
                'sort_dir': 'desc'
            }
            
            data = self._make_request('/cryptocurrency/listings/latest', params)
            
            if isinstance(data, list):
                # Extract relevant info
                new_coins = []
                for coin in data:
                    try:
                        quote = coin.get('quote', {}).get('USD', {})
                        new_coins.append({
                            'symbol': coin.get('symbol'),
                            'name': coin.get('name'),
                            'price': quote.get('price', 0),
                            'date_added': coin.get('date_added'),
                            'rank': coin.get('cmc_rank')
                        })
                    except (KeyError, TypeError):
                        continue
                
                logger.info(f"Fetched {len(new_coins)} new listings from CoinMarketCap")
                return new_coins
            
            return []
        except Exception as e:
            logger.error(f"Error fetching new listings: {e}")
            return []
    
    def get_symbols_list(self, limit: int = 100) -> List[str]:
        """Get list of cryptocurrency symbols.
        
        Args:
            limit: Number of symbols to return
            
        Returns:
            List of symbols
        """
        try:
            listings = self.get_listings_latest(limit=limit)
            symbols = [coin.get('symbol') for coin in listings if 'symbol' in coin]
            return symbols
        except Exception as e:
            logger.error(f"Error fetching symbols: {e}")
            return []
    
    def get_quote(self, symbol: str) -> Optional[Dict]:
        """Get latest quote for a specific cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Quote data or None
        """
        try:
            params = {
                'symbol': symbol,
                'convert': 'USD'
            }
            
            data = self._make_request('/cryptocurrency/quotes/latest', params)
            
            if isinstance(data, dict) and symbol in data:
                return data[symbol]
            
            return None
        except Exception as e:
            logger.error(f"Error fetching quote for {symbol}: {e}")
            return None
    
    def get_metadata(self, symbol: str) -> Optional[Dict]:
        """Get metadata for a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Metadata or None
        """
        try:
            params = {'symbol': symbol}
            data = self._make_request('/cryptocurrency/info', params)
            
            if isinstance(data, dict) and symbol in data:
                return data[symbol]
            
            return None
        except Exception as e:
            logger.error(f"Error fetching metadata for {symbol}: {e}")
            return None
