"""Coinbase API client for fetching cryptocurrency data."""
import requests
from typing import Dict, List, Optional
from loguru import logger
import time


class CoinbaseClient:
    """Client for interacting with Coinbase API."""
    
    BASE_URL = "https://api.coinbase.com/v2"
    
    def __init__(self, api_key: str = None, api_secret: str = None):
        """Initialize the Coinbase client.
        
        Args:
            api_key: Coinbase API key (optional for public endpoints)
            api_secret: Coinbase API secret (optional for public endpoints)
        """
        self.api_key = api_key
        self.api_secret = api_secret
        self.session = requests.Session()
        
    def get_exchange_rates(self, currency: str = 'USD') -> Dict:
        """Get current exchange rates for all cryptocurrencies.
        
        Args:
            currency: Base currency (default: USD)
            
        Returns:
            Dictionary of cryptocurrency exchange rates
        """
        try:
            url = f"{self.BASE_URL}/exchange-rates?currency={currency}"
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            return data.get('data', {}).get('rates', {})
        except Exception as e:
            logger.error(f"Error fetching exchange rates: {e}")
            return {}
    
    def get_spot_price(self, crypto_pair: str) -> Optional[float]:
        """Get current spot price for a cryptocurrency pair.
        
        Args:
            crypto_pair: Trading pair (e.g., 'BTC-USD', 'ETH-USD')
            
        Returns:
            Current spot price as float, or None if error
        """
        try:
            url = f"{self.BASE_URL}/prices/{crypto_pair}/spot"
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            return float(data.get('data', {}).get('amount', 0))
        except requests.exceptions.HTTPError as e:
            # 404 errors are expected for coins not listed on Coinbase - log as debug
            if e.response.status_code == 404:
                logger.debug(f"Coin not available on Coinbase: {crypto_pair}")
            else:
                logger.error(f"Error fetching spot price for {crypto_pair}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error fetching spot price for {crypto_pair}: {e}")
            return None
    
    def get_top_cryptocurrencies(self, limit: int = 20) -> List[str]:
        """Get list of top cryptocurrencies by market cap.
        
        Note: Coinbase API doesn't directly provide market cap rankings.
        This returns commonly traded pairs on Coinbase.
        
        Args:
            limit: Number of cryptocurrencies to return
            
        Returns:
            List of cryptocurrency symbols
        """
        # Major cryptocurrencies typically available on Coinbase
        top_coins = [
            'BTC', 'ETH', 'USDT', 'BNB', 'SOL', 'XRP', 'USDC', 'ADA', 
            'AVAX', 'DOGE', 'DOT', 'TRX', 'MATIC', 'LTC', 'SHIB', 'BCH',
            'LINK', 'UNI', 'ATOM', 'XLM', 'ALGO', 'APT', 'NEAR', 'FIL'
        ]
        return top_coins[:limit]
    
    def get_historical_prices(self, crypto_pair: str, days: int = 7) -> List[float]:
        """Get historical price data for a cryptocurrency.
        
        Note: This is a simplified version. For production, use a more 
        comprehensive API or data provider.
        
        Args:
            crypto_pair: Trading pair (e.g., 'BTC-USD')
            days: Number of days of historical data
            
        Returns:
            List of historical prices
        """
        try:
            # Coinbase API doesn't provide historical data in free tier
            # This is a placeholder that returns current price
            # For real implementation, consider using CoinGecko or CryptoCompare
            current_price = self.get_spot_price(crypto_pair)
            if current_price:
                # Simulate some price variation for demo
                return [current_price] * days
            return []
        except Exception as e:
            logger.error(f"Error fetching historical prices: {e}")
            return []
    
    def get_market_data(self, symbol: str) -> Dict:
        """Get comprehensive market data for a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol (e.g., 'BTC', 'ETH')
            
        Returns:
            Dictionary with market data including price, volume, etc.
        """
        try:
            pair = f"{symbol}-USD"
            
            # Get current price
            buy_url = f"{self.BASE_URL}/prices/{pair}/buy"
            sell_url = f"{self.BASE_URL}/prices/{pair}/sell"
            spot_url = f"{self.BASE_URL}/prices/{pair}/spot"
            
            buy_response = self.session.get(buy_url)
            sell_response = self.session.get(sell_url)
            spot_response = self.session.get(spot_url)
            
            market_data = {
                'symbol': symbol,
                'buy_price': float(buy_response.json().get('data', {}).get('amount', 0)),
                'sell_price': float(sell_response.json().get('data', {}).get('amount', 0)),
                'spot_price': float(spot_response.json().get('data', {}).get('amount', 0)),
                'timestamp': time.time()
            }
            
            # Calculate spread
            if market_data['buy_price'] and market_data['sell_price']:
                market_data['spread'] = market_data['buy_price'] - market_data['sell_price']
                market_data['spread_percent'] = (market_data['spread'] / market_data['buy_price']) * 100
            
            return market_data
            
        except Exception as e:
            logger.error(f"Error fetching market data for {symbol}: {e}")
            return {}
    
    def batch_get_prices(self, symbols: List[str]) -> Dict[str, float]:
        """Get current prices for multiple cryptocurrencies.
        
        Args:
            symbols: List of cryptocurrency symbols
            
        Returns:
            Dictionary mapping symbols to current prices
        """
        prices = {}
        for symbol in symbols:
            pair = f"{symbol}-USD"
            price = self.get_spot_price(pair)
            if price:
                prices[symbol] = price
            time.sleep(0.1)  # Rate limiting
        return prices
