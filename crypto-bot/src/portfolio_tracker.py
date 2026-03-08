"""Sell signal detector and portfolio tracking."""
import json
from typing import Dict, List, Optional
from pathlib import Path
from datetime import datetime
from loguru import logger


class PortfolioTracker:
    """Tracks cryptocurrency holdings and monitors for sell signals."""
    
    def __init__(
        self,
        data_dir: Path,
        profit_threshold: float,
        stop_loss_threshold: float,
        max_hold_minutes: int = 0,
        trailing_stop_enabled: bool = True,
        trailing_stop_drop_percent: float = 5.0,
    ):
        """Initialize portfolio tracker.
        
        Args:
            data_dir: Directory for storing portfolio data
            profit_threshold: Percentage gain to trigger sell signal
            stop_loss_threshold: Percentage loss to trigger sell signal (negative value)
        """
        self.data_dir = data_dir
        self.data_dir.mkdir(exist_ok=True)
        self.portfolio_file = self.data_dir / 'portfolio.json'
        self.recent_exits_file = self.data_dir / 'recent_exits.json'
        self.profit_threshold = profit_threshold
        self.stop_loss_threshold = stop_loss_threshold
        self.max_hold_minutes = int(max_hold_minutes) if max_hold_minutes else 0
        self.trailing_stop_enabled = bool(trailing_stop_enabled)
        self.trailing_stop_drop_percent = float(trailing_stop_drop_percent)
        self.portfolio = self._load_portfolio()
        self.recent_exits = self._load_recent_exits()

    def _load_recent_exits(self) -> Dict:
        if self.recent_exits_file.exists():
            try:
                with open(self.recent_exits_file, 'r') as f:
                    data = json.load(f)
                    return data if isinstance(data, dict) else {}
            except Exception as e:
                logger.error(f"Error loading recent exits: {e}")
        return {}

    def _save_recent_exits(self):
        try:
            with open(self.recent_exits_file, 'w') as f:
                json.dump(self.recent_exits, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving recent exits: {e}")

    def record_exit(self, symbol: str):
        sym = (symbol or '').upper()
        if not sym:
            return
        self.recent_exits[sym] = datetime.now().isoformat()
        self._save_recent_exits()

    def can_open_new_position(self, symbol: str, cooldown_minutes: int) -> bool:
        """True if no open position and last exit is older than cooldown_minutes."""
        if self.has_open_position(symbol):
            return False

        cooldown = int(cooldown_minutes) if cooldown_minutes else 0
        if cooldown <= 0:
            return True

        sym = (symbol or '').upper()
        last_exit = self.recent_exits.get(sym)
        if not last_exit:
            return True

        try:
            last_dt = datetime.fromisoformat(last_exit)
            minutes_since = (datetime.now() - last_dt).total_seconds() / 60
            return minutes_since >= cooldown
        except Exception:
            return True

    def has_open_position(self, symbol: str) -> bool:
        """Return True if there is any open position for the symbol."""
        sym = (symbol or '').upper()
        for position in self.portfolio.values():
            if str(position.get('symbol', '')).upper() == sym:
                return True
        return False
    
    def _load_portfolio(self) -> Dict:
        """Load portfolio from disk."""
        if self.portfolio_file.exists():
            try:
                with open(self.portfolio_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading portfolio: {e}")
        return {}
    
    def _save_portfolio(self):
        """Save portfolio to disk."""
        try:
            with open(self.portfolio_file, 'w') as f:
                json.dump(self.portfolio, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving portfolio: {e}")
    
    def add_position(self, symbol: str, entry_price: float, 
                    amount: float, notes: str = ""):
        """Add a new position to the portfolio.
        
        Args:
            symbol: Cryptocurrency symbol
            entry_price: Purchase price
            amount: Amount purchased
            notes: Optional notes about the purchase
        """
        position_id = f"{symbol}_{datetime.now().timestamp()}"
        
        self.portfolio[position_id] = {
            'symbol': symbol,
            'entry_price': entry_price,
            'amount': amount,
            'entry_date': datetime.now().isoformat(),
            'notes': notes,
            'highest_price': entry_price,
            'lowest_price': entry_price,
            'alerts_sent': []
        }
        
        self._save_portfolio()
        logger.info(f"Added position: {symbol} at ${entry_price}")
    
    def remove_position(self, position_id: str):
        """Remove a position from the portfolio.
        
        Args:
            position_id: Position identifier
        """
        if position_id in self.portfolio:
            symbol = self.portfolio[position_id]['symbol']
            del self.portfolio[position_id]
            self._save_portfolio()
            logger.info(f"Removed position: {position_id}")
    
    def update_price(self, symbol: str, current_price: float):
        """Update current price for all positions of a symbol.
        
        Args:
            symbol: Cryptocurrency symbol
            current_price: Current price
        """
        for position_id, position in self.portfolio.items():
            if position['symbol'] == symbol:
                # Update highest and lowest prices
                if current_price > position['highest_price']:
                    position['highest_price'] = current_price
                if current_price < position['lowest_price']:
                    position['lowest_price'] = current_price
        
        self._save_portfolio()
    
    def check_sell_signals(self, current_prices: Dict[str, float]) -> List[Dict]:
        """Check all positions for sell signals.
        
        Args:
            current_prices: Dictionary mapping symbols to current prices
            
        Returns:
            List of sell signals with position details
        """
        sell_signals = []
        
        for position_id, position in self.portfolio.items():
            symbol = position['symbol']
            entry_price = position['entry_price']
            
            if symbol not in current_prices:
                continue
            
            current_price = current_prices[symbol]
            self.update_price(symbol, current_price)
            
            # Calculate profit/loss percentage
            profit_percent = ((current_price - entry_price) / entry_price) * 100
            
            # Check for sell signals
            signal = self._evaluate_sell_signal(
                position_id, position, current_price, profit_percent
            )
            
            if signal:
                sell_signals.append(signal)
        
        return sell_signals
    
    def _evaluate_sell_signal(self, position_id: str, position: Dict,
                              current_price: float, profit_percent: float) -> Optional[Dict]:
        """Evaluate if a position should trigger a sell signal.
        
        Args:
            position_id: Position identifier
            position: Position data
            current_price: Current price
            profit_percent: Profit/loss percentage
            
        Returns:
            Sell signal dictionary or None
        """
        signal = None
        reason = None
        priority = "normal"
        
        # Check profit threshold
        if profit_percent >= self.profit_threshold:
            reason = f"Profit target reached ({profit_percent:+.2f}%)"
            priority = "high"
            signal_type = "profit_target"
        
        # Check stop loss threshold
        elif profit_percent <= self.stop_loss_threshold:
            reason = f"Stop loss triggered ({profit_percent:+.2f}%)"
            priority = "critical"
            signal_type = "stop_loss"

        # Time-based exit
        elif self.max_hold_minutes > 0 and position.get('entry_date'):
            try:
                entry_dt = datetime.fromisoformat(position['entry_date'])
                minutes_open = (datetime.now() - entry_dt).total_seconds() / 60
                if minutes_open >= self.max_hold_minutes:
                    reason = f"Max hold time exceeded ({minutes_open:.0f} min)"
                    priority = "high"
                    signal_type = "time_exit"
            except Exception:
                pass
        
        # Check trailing stop (sell if price drops X% from highest)
        elif self.trailing_stop_enabled and position['highest_price'] > position['entry_price']:
            trailing_drop = ((current_price - position['highest_price']) / 
                           position['highest_price']) * 100
            
            if trailing_drop <= -abs(self.trailing_stop_drop_percent):
                reason = f"Trailing stop triggered (down {trailing_drop:.2f}% from peak)"
                priority = "high"
                signal_type = "trailing_stop"
        
        # Check if we've already sent this type of alert for this position
        if reason and signal_type not in position.get('alerts_sent', []):
            signal = {
                'position_id': position_id,
                'symbol': position['symbol'],
                'entry_price': position['entry_price'],
                'current_price': current_price,
                'profit_percent': profit_percent,
                'reason': reason,
                'priority': priority,
                'signal_type': signal_type,
                'amount': position['amount'],
                'entry_date': position['entry_date']
            }
            
            # Mark alert as sent
            if 'alerts_sent' not in position:
                position['alerts_sent'] = []
            position['alerts_sent'].append(signal_type)
            self._save_portfolio()
        
        return signal
    
    def get_portfolio_summary(self, current_prices: Dict[str, float]) -> Dict:
        """Get portfolio summary with current values.
        
        Args:
            current_prices: Dictionary mapping symbols to current prices
            
        Returns:
            Portfolio summary dictionary
        """
        total_invested = 0
        total_current_value = 0
        positions_summary = []
        
        for position_id, position in self.portfolio.items():
            symbol = position['symbol']
            entry_price = position['entry_price']
            amount = position['amount']
            
            invested = entry_price * amount
            total_invested += invested
            
            if symbol in current_prices:
                current_price = current_prices[symbol]
                current_value = current_price * amount
                total_current_value += current_value
                profit_percent = ((current_price - entry_price) / entry_price) * 100
            else:
                current_price = entry_price
                current_value = invested
                total_current_value += current_value
                profit_percent = 0
            
            positions_summary.append({
                'position_id': position_id,
                'symbol': symbol,
                'entry_price': entry_price,
                'current_price': current_price,
                'amount': amount,
                'invested': invested,
                'current_value': current_value,
                'profit_loss': current_value - invested,
                'profit_percent': profit_percent
            })
        
        total_profit_loss = total_current_value - total_invested
        total_profit_percent = ((total_current_value - total_invested) / 
                               total_invested * 100) if total_invested > 0 else 0
        
        return {
            'positions': positions_summary,
            'total_invested': total_invested,
            'total_current_value': total_current_value,
            'total_profit_loss': total_profit_loss,
            'total_profit_percent': total_profit_percent,
            'num_positions': len(self.portfolio)
        }
    
    def get_position(self, position_id: str) -> Optional[Dict]:
        """Get details of a specific position.
        
        Args:
            position_id: Position identifier
            
        Returns:
            Position dictionary or None
        """
        return self.portfolio.get(position_id)
    
    def list_positions(self, symbol: Optional[str] = None) -> List[Dict]:
        """List all positions, optionally filtered by symbol.
        
        Args:
            symbol: Optional symbol to filter by
            
        Returns:
            List of positions
        """
        positions = []
        for position_id, position in self.portfolio.items():
            if symbol is None or position['symbol'] == symbol:
                positions.append({
                    'position_id': position_id,
                    **position
                })
        return positions
