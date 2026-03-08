"""Automated trade execution with safety limits and controls."""
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from loguru import logger
from coinbase.wallet.client import Client
import json
from pathlib import Path


class TradeExecutor:
    """Executes cryptocurrency trades with strict safety controls."""
    
    def __init__(self, api_key: str, api_secret: str, config, data_dir: Path):
        """Initialize trade executor.
        
        Args:
            api_key: Coinbase API key
            api_secret: Coinbase API secret
            config: Configuration object
            data_dir: Directory for storing trade history
        """
        self.config = config
        self.data_dir = data_dir
        self.data_dir.mkdir(exist_ok=True)
        self.trade_history_file = self.data_dir / 'trade_history.json'
        self.daily_stats_file = self.data_dir / 'daily_stats.json'
        
        # Initialize Coinbase client for trading
        try:
            self.client = Client(api_key, api_secret)
            logger.info("Coinbase trading client initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Coinbase client: {e}")
            self.client = None
        
        self.trade_history = self._load_trade_history()
        self.daily_stats = self._load_daily_stats()
        
        # SAFETY CHECKS
        if not config.TRADING_ONLY_MODE:
            logger.critical("⚠️ TRADING_ONLY_MODE must be enabled for safety!")
        if config.ALLOW_WITHDRAWALS:
            logger.critical("⚠️ ALLOW_WITHDRAWALS should be False!")
        if config.ALLOW_DEPOSITS:
            logger.critical("⚠️ ALLOW_DEPOSITS should be False!")
    
    def _load_trade_history(self) -> List[Dict]:
        """Load trade history from disk."""
        if self.trade_history_file.exists():
            try:
                with open(self.trade_history_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading trade history: {e}")
        return []
    
    def _save_trade_history(self):
        """Save trade history to disk."""
        try:
            with open(self.trade_history_file, 'w') as f:
                json.dump(self.trade_history, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving trade history: {e}")
    
    def _load_daily_stats(self) -> Dict:
        """Load daily trading statistics."""
        if self.daily_stats_file.exists():
            try:
                with open(self.daily_stats_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading daily stats: {e}")
        return {'date': datetime.now().date().isoformat(), 'total_traded': 0.0, 'trades': 0}
    
    def _save_daily_stats(self):
        """Save daily trading statistics."""
        try:
            with open(self.daily_stats_file, 'w') as f:
                json.dump(self.daily_stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving daily stats: {e}")
    
    def _reset_daily_stats_if_needed(self):
        """Reset daily stats if it's a new day."""
        today = datetime.now().date().isoformat()
        if self.daily_stats.get('date') != today:
            self.daily_stats = {'date': today, 'total_traded': 0.0, 'trades': 0}
            self._save_daily_stats()
    
    def can_execute_trade(self, amount_usd: float) -> Tuple[bool, str]:
        """Check if trade can be executed based on safety limits.
        
        Args:
            amount_usd: Trade amount in USD
            
        Returns:
            Tuple of (can_trade, reason)
        """
        # Check if trading is enabled
        if not self.config.AUTO_TRADING_ENABLED:
            return False, "Auto trading is disabled"
        
        if self.config.RECOMMENDATION_ONLY:
            return False, "Bot is in recommendation-only mode"
        
        if not self.client:
            return False, "Coinbase client not initialized"
        
        # Check single trade limit
        if amount_usd > self.config.MAX_TRADE_AMOUNT:
            return False, f"Trade amount ${amount_usd:.2f} exceeds max ${self.config.MAX_TRADE_AMOUNT:.2f}"
        
        # Check daily limit
        self._reset_daily_stats_if_needed()
        if self.daily_stats['total_traded'] + amount_usd > self.config.DAILY_TRADE_LIMIT:
            remaining = self.config.DAILY_TRADE_LIMIT - self.daily_stats['total_traded']
            return False, f"Daily limit reached. Remaining: ${remaining:.2f}"
        
        return True, "Trade approved"
    
    def execute_buy(self, symbol: str, amount_usd: float, confidence_score: float,
                   reason: str = "") -> Optional[Dict]:
        """Execute a buy order.
        
        Args:
            symbol: Cryptocurrency symbol (e.g., 'BTC', 'ETH')
            amount_usd: Amount to buy in USD
            confidence_score: AI confidence score (0-100)
            reason: Reason for buying
            
        Returns:
            Trade result dictionary or None if failed
        """
        # Safety checks
        can_trade, reason_msg = self.can_execute_trade(amount_usd)
        if not can_trade:
            logger.warning(f"Cannot execute buy: {reason_msg}")
            return None
        
        # Check confidence score
        if confidence_score < self.config.MIN_CONFIDENCE_SCORE:
            logger.warning(f"Confidence score {confidence_score:.1f} below minimum {self.config.MIN_CONFIDENCE_SCORE}")
            return None
        
        try:
            logger.info(f"🔵 EXECUTING BUY: {symbol} for ${amount_usd:.2f} (confidence: {confidence_score:.1f})")
            
            # Get primary account (USD wallet)
            account = self.client.get_primary_account()
            
            # Execute buy order
            # Note: Coinbase API uses 'buy' method on the account
            buy_result = account.buy(
                amount=str(amount_usd),
                currency='USD',
                payment_method=None  # Use account balance (no bank transfers!)
            )
            
            # Record trade
            trade_record = {
                'trade_id': buy_result.get('id', f"buy_{datetime.now().timestamp()}"),
                'type': 'BUY',
                'symbol': symbol,
                'amount_usd': amount_usd,
                'amount_crypto': float(buy_result.get('amount', {}).get('amount', 0)),
                'price': float(buy_result.get('subtotal', {}).get('amount', 0)) / float(buy_result.get('amount', {}).get('amount', 1)),
                'confidence_score': confidence_score,
                'reason': reason,
                'timestamp': datetime.now().isoformat(),
                'status': buy_result.get('status', 'completed')
            }
            
            self.trade_history.append(trade_record)
            self._save_trade_history()
            
            # Update daily stats
            self.daily_stats['total_traded'] += amount_usd
            self.daily_stats['trades'] += 1
            self._save_daily_stats()
            
            logger.success(f"✅ BUY ORDER EXECUTED: {symbol} - ${amount_usd:.2f}")
            return trade_record
            
        except Exception as e:
            logger.error(f"Failed to execute buy order: {e}")
            return None
    
    def execute_sell(self, symbol: str, amount_crypto: float, reason: str = "") -> Optional[Dict]:
        """Execute a sell order.
        
        Args:
            symbol: Cryptocurrency symbol
            amount_crypto: Amount of crypto to sell
            reason: Reason for selling
            
        Returns:
            Trade result dictionary or None if failed
        """
        # Safety checks
        if not self.config.AUTO_TRADING_ENABLED or self.config.RECOMMENDATION_ONLY:
            logger.warning("Auto trading disabled")
            return None
        
        if not self.client:
            logger.warning("Coinbase client not initialized")
            return None
        
        try:
            logger.info(f"🔴 EXECUTING SELL: {amount_crypto} {symbol}")
            
            # Get the cryptocurrency account
            accounts = self.client.get_accounts()
            crypto_account = None
            for account in accounts.data:
                if account.currency == symbol:
                    crypto_account = account
                    break
            
            if not crypto_account:
                logger.error(f"No {symbol} account found")
                return None
            
            # Execute sell order
            sell_result = crypto_account.sell(
                amount=str(amount_crypto),
                currency=symbol
            )
            
            # Record trade
            trade_record = {
                'trade_id': sell_result.get('id', f"sell_{datetime.now().timestamp()}"),
                'type': 'SELL',
                'symbol': symbol,
                'amount_crypto': amount_crypto,
                'amount_usd': float(sell_result.get('subtotal', {}).get('amount', 0)),
                'price': float(sell_result.get('subtotal', {}).get('amount', 0)) / amount_crypto if amount_crypto > 0 else 0,
                'reason': reason,
                'timestamp': datetime.now().isoformat(),
                'status': sell_result.get('status', 'completed')
            }
            
            self.trade_history.append(trade_record)
            self._save_trade_history()
            
            # Update daily stats
            self.daily_stats['total_traded'] += trade_record['amount_usd']
            self.daily_stats['trades'] += 1
            self._save_daily_stats()
            
            logger.success(f"✅ SELL ORDER EXECUTED: {symbol} - ${trade_record['amount_usd']:.2f}")
            return trade_record
            
        except Exception as e:
            logger.error(f"Failed to execute sell order: {e}")
            return None
    
    def get_account_balance(self, symbol: str = 'USD') -> float:
        """Get account balance for a currency.
        
        Args:
            symbol: Currency symbol (default: USD)
            
        Returns:
            Balance amount
        """
        if not self.client:
            return 0.0
        
        try:
            accounts = self.client.get_accounts()
            for account in accounts.data:
                if account.currency == symbol:
                    return float(account.balance.amount)
            return 0.0
        except Exception as e:
            logger.error(f"Error getting balance: {e}")
            return 0.0
    
    def get_portfolio_value(self) -> Dict:
        """Get total portfolio value across all assets.
        
        Returns:
            Dictionary with portfolio details
        """
        if not self.client:
            return {'total_usd': 0.0, 'assets': []}
        
        try:
            accounts = self.client.get_accounts()
            portfolio = {'total_usd': 0.0, 'assets': []}
            
            for account in accounts.data:
                balance = float(account.balance.amount)
                if balance > 0:
                    native_balance = float(account.native_balance.amount)
                    portfolio['assets'].append({
                        'symbol': account.currency,
                        'balance': balance,
                        'value_usd': native_balance
                    })
                    portfolio['total_usd'] += native_balance
            
            return portfolio
        except Exception as e:
            logger.error(f"Error getting portfolio value: {e}")
            return {'total_usd': 0.0, 'assets': []}
    
    def get_trade_summary(self, days: int = 7) -> Dict:
        """Get trading summary for the past N days.
        
        Args:
            days: Number of days to include
            
        Returns:
            Summary dictionary
        """
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        recent_trades = [t for t in self.trade_history if t['timestamp'] > cutoff]
        
        total_bought = sum(t['amount_usd'] for t in recent_trades if t['type'] == 'BUY')
        total_sold = sum(t['amount_usd'] for t in recent_trades if t['type'] == 'SELL')
        
        return {
            'total_trades': len(recent_trades),
            'buy_trades': len([t for t in recent_trades if t['type'] == 'BUY']),
            'sell_trades': len([t for t in recent_trades if t['type'] == 'SELL']),
            'total_bought_usd': total_bought,
            'total_sold_usd': total_sold,
            'net_flow': total_sold - total_bought,
            'period_days': days
        }
    
    def swap_coins(self, from_symbol: str, to_symbol: str, 
                   amount: float = None, percentage: float = None,
                   reason: str = "") -> Optional[Dict]:
        """Swap one cryptocurrency for another (sell from_symbol, buy to_symbol).
        
        Args:
            from_symbol: Coin to sell (e.g., 'DOGE')
            to_symbol: Coin to buy (e.g., 'BTC')
            amount: Amount of from_symbol to sell (optional)
            percentage: Percentage of holdings to sell (0-100, optional)
            reason: Reason for swap
            
        Returns:
            Swap result dictionary or None if failed
        """
        if not self.config.AUTO_TRADING_ENABLED:
            logger.warning("Auto trading is disabled. Enable AUTO_TRADING_ENABLED in .env")
            return None
        
        if self.config.RECOMMENDATION_ONLY:
            logger.warning("Bot is in recommendation-only mode. Set RECOMMENDATION_ONLY=False in .env")
            return None
        
        if not self.client:
            logger.error("Coinbase client not initialized")
            return None
        
        try:
            # Get current balance of source coin
            current_balance = self.get_account_balance(from_symbol)
            if current_balance <= 0:
                logger.error(f"No {from_symbol} balance to swap")
                return None
            
            # Determine amount to sell
            if percentage is not None:
                sell_amount = current_balance * (min(100, max(0, percentage)) / 100.0)
            elif amount is not None:
                sell_amount = min(amount, current_balance)
            else:
                sell_amount = current_balance  # Sell all
            
            if sell_amount <= 0:
                logger.error("Sell amount must be greater than 0")
                return None
            
            logger.info(f"🔄 SWAP: {sell_amount:.6f} {from_symbol} → {to_symbol}")
            
            # Step 1: Sell the source coin
            sell_result = self.execute_sell(from_symbol, sell_amount, reason=f"Swap to {to_symbol}: {reason}")
            
            if not sell_result:
                logger.error(f"Failed to sell {from_symbol}")
                return None
            
            usd_received = sell_result.get('amount_usd', 0)
            logger.info(f"✅ Sold {sell_amount:.6f} {from_symbol} for ${usd_received:.2f}")
            
            # Step 2: Buy the target coin with proceeds
            buy_result = self.execute_buy(
                to_symbol, 
                usd_received, 
                confidence_score=100,  # Skip confidence check for manual swaps
                reason=f"Swap from {from_symbol}: {reason}"
            )
            
            if not buy_result:
                logger.error(f"Failed to buy {to_symbol}. USD remains in account.")
                return {
                    'status': 'partial',
                    'sold': sell_result,
                    'bought': None,
                    'message': f"Sold {from_symbol} but failed to buy {to_symbol}. ${usd_received:.2f} in USD."
                }
            
            crypto_received = buy_result.get('amount_crypto', 0)
            logger.success(f"✅ SWAP COMPLETE: {sell_amount:.6f} {from_symbol} → {crypto_received:.6f} {to_symbol}")
            
            return {
                'status': 'completed',
                'from_symbol': from_symbol,
                'from_amount': sell_amount,
                'to_symbol': to_symbol,
                'to_amount': crypto_received,
                'usd_value': usd_received,
                'sell_result': sell_result,
                'buy_result': buy_result,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Swap failed: {e}")
            return None
    
    def liquidate_to_usd(self, symbol: str, amount: float = None, 
                         percentage: float = None) -> Optional[Dict]:
        """Liquidate (sell) a coin to USD.
        
        Args:
            symbol: Coin to sell
            amount: Amount to sell (optional, sells all if not specified)
            percentage: Percentage to sell (0-100, optional)
            
        Returns:
            Sell result or None
        """
        if not self.client:
            logger.error("Coinbase client not initialized")
            return None
        
        current_balance = self.get_account_balance(symbol)
        if current_balance <= 0:
            logger.error(f"No {symbol} balance to liquidate")
            return None
        
        if percentage is not None:
            sell_amount = current_balance * (min(100, max(0, percentage)) / 100.0)
        elif amount is not None:
            sell_amount = min(amount, current_balance)
        else:
            sell_amount = current_balance
        
        return self.execute_sell(symbol, sell_amount, reason="Liquidation to USD")
