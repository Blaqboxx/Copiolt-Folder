"""AI-powered cryptocurrency analyzer for identifying profitable trading opportunities."""
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from loguru import logger
from datetime import datetime, timedelta
import json
from pathlib import Path
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
import pickle


class CryptoAnalyzer:
    """Analyzes cryptocurrencies to identify potential profit opportunities."""
    
    def __init__(
        self,
        data_dir: Path,
        enable_ml: bool = True,
        enable_volume: bool = True,
        strategy_config: Optional[Dict] = None,
    ):
        """Initialize the analyzer.
        
        Args:
            data_dir: Directory for storing historical data and models
            enable_ml: Enable machine learning predictions
            enable_volume: Enable volume analysis
        """
        self.data_dir = data_dir
        self.data_dir.mkdir(exist_ok=True)
        self.price_history_file = self.data_dir / 'price_history.json'
        self.volume_history_file = self.data_dir / 'volume_history.json'
        self.model_file = self.data_dir / 'ml_model.pkl'
        
        self.price_history = self._load_price_history()
        self.volume_history = self._load_volume_history()
        
        self.enable_ml = enable_ml
        self.enable_volume = enable_volume
        self.strategy_config = strategy_config or {}
        self.ml_model = None
        self.scaler = StandardScaler()
        
        if enable_ml:
            self._load_or_create_model()
        
    def _load_price_history(self) -> Dict:
        """Load price history from disk."""
        if self.price_history_file.exists():
            try:
                with open(self.price_history_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading price history: {e}")
        return {}
    
    def _save_price_history(self):
        """Save price history to disk."""
        try:
            with open(self.price_history_file, 'w') as f:
                json.dump(self.price_history, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving price history: {e}")
    
    def _load_volume_history(self) -> Dict:
        """Load volume history from disk."""
        if self.volume_history_file.exists():
            try:
                with open(self.volume_history_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading volume history: {e}")
        return {}
    
    def _save_volume_history(self):
        """Save volume history to disk."""
        try:
            with open(self.volume_history_file, 'w') as f:
                json.dump(self.volume_history, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving volume history: {e}")
    
    def _load_or_create_model(self):
        """Load existing ML model or create new one."""
        if self.model_file.exists():
            try:
                with open(self.model_file, 'rb') as f:
                    saved_data = pickle.load(f)
                    self.ml_model = saved_data['model']
                    self.scaler = saved_data['scaler']
                logger.info("ML model loaded from disk")
            except Exception as e:
                logger.warning(f"Could not load model: {e}. Creating new model.")
                self._create_new_model()
        else:
            self._create_new_model()
    
    def _create_new_model(self):
        """Create a new ML model for price prediction."""
        self.ml_model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            random_state=42
        )
        logger.info("Created new ML model")
    
    def _save_model(self):
        """Save ML model to disk."""
        try:
            with open(self.model_file, 'wb') as f:
                pickle.dump({
                    'model': self.ml_model,
                    'scaler': self.scaler
                }, f)
        except Exception as e:
            logger.error(f"Error saving model: {e}")
    
    def update_price_data(self, symbol: str, price: float, volume: float = 0, timestamp: float = None):
        """Update price and volume history for a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol
            price: Current price
            volume: Trading volume (if available)
            timestamp: Unix timestamp (uses current time if None)
        """
        if timestamp is None:
            timestamp = datetime.now().timestamp()
        
        if symbol not in self.price_history:
            self.price_history[symbol] = []
        
        self.price_history[symbol].append({
            'price': price,
            'timestamp': timestamp
        })
        
        # Keep only last 30 days of price data
        cutoff = (datetime.now() - timedelta(days=30)).timestamp()
        self.price_history[symbol] = [
            entry for entry in self.price_history[symbol]
            if entry['timestamp'] > cutoff
        ]
        
        self._save_price_history()
        
        # Update volume history
        if self.enable_volume and volume > 0:
            if symbol not in self.volume_history:
                self.volume_history[symbol] = []
            
            self.volume_history[symbol].append({
                'volume': volume,
                'timestamp': timestamp
            })
            
            # Keep only last 30 days of volume data
            self.volume_history[symbol] = [
                entry for entry in self.volume_history[symbol]
                if entry['timestamp'] > cutoff
            ]
            self._save_volume_history()
    
    def calculate_price_change(self, symbol: str, period_hours: float = 24) -> float:
        """Calculate price change percentage over a period.
        
        Args:
            symbol: Cryptocurrency symbol
            period_hours: Time period in hours
            
        Returns:
            Price change percentage (positive or negative)
        """
        if symbol not in self.price_history or len(self.price_history[symbol]) < 2:
            return 0.0
        
        cutoff = (datetime.now() - timedelta(hours=float(period_hours))).timestamp()
        recent_prices = [
            entry for entry in self.price_history[symbol]
            if entry['timestamp'] > cutoff
        ]
        
        if len(recent_prices) < 2:
            return 0.0
        
        old_price = recent_prices[0]['price']
        new_price = recent_prices[-1]['price']
        
        if old_price == 0:
            return 0.0
        
        return ((new_price - old_price) / old_price) * 100

    def _get_sorted_price_entries(self, symbol: str) -> List[Dict]:
        entries = self.price_history.get(symbol, [])
        if not entries:
            return []
        return sorted(entries, key=lambda e: e.get('timestamp', 0))

    def _get_sorted_volume_entries(self, symbol: str) -> List[Dict]:
        entries = self.volume_history.get(symbol, [])
        if not entries:
            return []
        return sorted(entries, key=lambda e: e.get('timestamp', 0))

    def _ema_last_two(self, prices: List[float], period: int) -> Tuple[Optional[float], Optional[float]]:
        if period <= 0 or len(prices) < period + 2:
            return None, None
        s = pd.Series(prices, dtype='float64')
        ema = s.ewm(span=period, adjust=False).mean()
        return float(ema.iloc[-2]), float(ema.iloc[-1])

    def calculate_rsi(self, symbol: str, period: int = 14) -> Optional[float]:
        """Calculate RSI using stored price history.

        Returns None if insufficient history.
        """
        prices = [e['price'] for e in self._get_sorted_price_entries(symbol)]
        if period <= 0 or len(prices) < period + 2:
            return None

        s = pd.Series(prices, dtype='float64')
        delta = s.diff()
        gain = delta.clip(lower=0)
        loss = (-delta).clip(lower=0)
        avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        val = rsi.iloc[-1]
        if pd.isna(val):
            return None
        return float(val)

    def is_volume_above_average(self, symbol: str, current_volume: float, lookback: int = 20) -> Optional[bool]:
        if current_volume <= 0:
            return None

        entries = self._get_sorted_volume_entries(symbol)
        volumes = [e.get('volume', 0) for e in entries if e.get('volume', 0) > 0]
        if len(volumes) < max(5, min(lookback, 20)):
            return None

        recent = volumes[-lookback:] if lookback > 0 else volumes
        avg = float(np.mean(recent)) if recent else 0.0
        if avg <= 0:
            return None
        return current_volume > avg

    def is_bullish_trend(self, symbol: str) -> Optional[bool]:
        """Bullish if 15m or 1h change is positive (based on stored samples)."""
        if symbol not in self.price_history or len(self.price_history[symbol]) < 4:
            return None

        change_15m = self.calculate_price_change(symbol, 0.25)
        change_1h = self.calculate_price_change(symbol, 1.0)
        return (change_15m > 0) or (change_1h > 0)

    def evaluate_ema_crossover(self, symbol: str, fast_period: int, slow_period: int) -> Tuple[Optional[bool], Optional[float], Optional[float]]:
        prices = [e['price'] for e in self._get_sorted_price_entries(symbol)]
        if len(prices) < max(fast_period, slow_period) + 2:
            return None, None, None

        fast_prev, fast_now = self._ema_last_two(prices, fast_period)
        slow_prev, slow_now = self._ema_last_two(prices, slow_period)
        if fast_prev is None or slow_prev is None or fast_now is None or slow_now is None:
            return None, None, None

        crossed_up = (fast_prev <= slow_prev) and (fast_now > slow_now)
        return crossed_up, fast_now, slow_now
    
    def calculate_volatility(self, symbol: str) -> float:
        """Calculate price volatility (standard deviation of returns).
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Volatility percentage
        """
        if symbol not in self.price_history or len(self.price_history[symbol]) < 2:
            return 0.0
        
        prices = [entry['price'] for entry in self.price_history[symbol]]
        
        if len(prices) < 2:
            return 0.0
        
        # Calculate returns
        returns = []
        for i in range(1, len(prices)):
            if prices[i-1] > 0:
                returns.append((prices[i] - prices[i-1]) / prices[i-1])
        
        if not returns:
            return 0.0
        
        return np.std(returns) * 100
    
    def calculate_momentum(self, symbol: str) -> float:
        """Calculate momentum score based on recent price trends.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Momentum score (-100 to +100)
        """
        if symbol not in self.price_history or len(self.price_history[symbol]) < 3:
            return 0.0
        
        prices = [entry['price'] for entry in self.price_history[symbol][-10:]]
        
        if len(prices) < 3:
            return 0.0
        
        # Calculate weighted average of recent changes
        momentum = 0.0
        weights = [3, 2, 1]  # More recent changes weighted higher
        
        for i, weight in enumerate(weights):
            if i >= len(prices) - 1:
                break
            
            idx = -(i + 1)
            if prices[idx - 1] > 0:
                change = ((prices[idx] - prices[idx - 1]) / prices[idx - 1]) * 100
                momentum += change * weight
        
        return momentum / sum(weights[:min(len(weights), len(prices) - 1)])
    
    def calculate_volume_trend(self, symbol: str) -> float:
        """Calculate volume trend over recent period.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Volume trend percentage
        """
        if symbol not in self.volume_history or len(self.volume_history[symbol]) < 10:
            return 0.0
        
        volumes = [entry['volume'] for entry in self.volume_history[symbol][-10:]]
        
        if len(volumes) >= 5:
            early_avg = np.mean(volumes[:5])
            late_avg = np.mean(volumes[-5:])
            
            if early_avg > 0:
                return ((late_avg - early_avg) / early_avg) * 100
        
        return 0.0
    
    def detect_volume_spike(self, symbol: str, current_volume: float) -> bool:
        """Detect if current volume is significantly higher than average.
        
        Args:
            symbol: Cryptocurrency symbol
            current_volume: Current trading volume
            
        Returns:
            True if volume spike detected
        """
        if symbol not in self.volume_history or len(self.volume_history[symbol]) < 5:
            return False
        
        recent_volumes = [entry['volume'] for entry in self.volume_history[symbol][-10:]]
        avg_volume = np.mean(recent_volumes)
        
        # Spike if current volume is 2x average or more
        return current_volume > (avg_volume * 2)
    
    def predict_price_movement(self, symbol: str, current_price: float, 
                               volume: float, price_change_24h: float,
                               momentum: float, volatility: float) -> Tuple[str, float]:
        """Use ML to predict price movement direction.
        
        Args:
            symbol: Cryptocurrency symbol
            current_price: Current price
            volume: Current volume
            price_change_24h: 24h price change
            momentum: Momentum score
            volatility: Volatility score
            
        Returns:
            Tuple of (prediction, confidence)
            prediction: 'UP', 'DOWN', or 'NEUTRAL'
            confidence: 0-100
        """
        if not self.ml_model or len(self.price_history.get(symbol, [])) < 20:
            return 'NEUTRAL', 0.0
        
        try:
            # Check if model is trained (has been fitted)
            model_is_trained = hasattr(self.ml_model, 'n_features_in_')
            scaler_is_fitted = hasattr(self.scaler, 'mean_')
            
            # Train model if needed (with existing data)
            if not model_is_trained or not scaler_is_fitted:
                self._train_model(symbol)
                # Check again after training
                model_is_trained = hasattr(self.ml_model, 'n_features_in_')
                scaler_is_fitted = hasattr(self.scaler, 'mean_')
            
            # Only make prediction if both model and scaler are trained
            if not model_is_trained or not scaler_is_fitted:
                logger.debug(f"ML model/scaler not trained yet for {symbol}, returning neutral")
                return 'NEUTRAL', 0.0
            
            # Prepare features
            features = np.array([[
                current_price,
                volume,
                price_change_24h,
                momentum,
                volatility
            ]])
            
            # Make prediction with trained model
            features_scaled = self.scaler.transform(features)
            prediction = self.ml_model.predict(features_scaled)[0]
            
            # Convert to direction and confidence
            if prediction > 2:
                return 'UP', min(abs(prediction) * 10, 100)
            elif prediction < -2:
                return 'DOWN', min(abs(prediction) * 10, 100)
            else:
                return 'NEUTRAL', 50.0
            
        except Exception as e:
            logger.error(f"ML prediction error: {e}")
            return 'NEUTRAL', 0.0
    
    def _train_model(self, symbol: str):
        """Train ML model with historical data.
        
        Args:
            symbol: Cryptocurrency symbol
        """
        try:
            if len(self.price_history.get(symbol, [])) < 20:
                return
            
            # Prepare training data
            prices = [entry['price'] for entry in self.price_history[symbol]]
            X = []
            y = []
            
            for i in range(len(prices) - 5):
                features = [
                    prices[i],  # current price
                    0,  # volume (placeholder)
                    ((prices[i] - prices[max(0, i-1)]) / prices[max(0, i-1)] * 100) if i > 0 else 0,  # price change
                    0,  # momentum (simplified)
                    np.std(prices[max(0, i-5):i+1]) if i >= 5 else 0  # volatility
                ]
                X.append(features)
                
                # Target: future price change
                future_change = ((prices[i+5] - prices[i]) / prices[i]) * 100
                y.append(future_change)
            
            if len(X) > 10:
                X = np.array(X)
                y = np.array(y)
                
                # Scale features
                X_scaled = self.scaler.fit_transform(X)
                
                # Train model
                self.ml_model.fit(X_scaled, y)
                self._save_model()
                logger.info(f"ML model trained on {len(X)} samples")
                
        except Exception as e:
            logger.error(f"Error training model: {e}")
    
    def analyze_crypto(self, symbol: str, current_price: float, 
                       volume: float = 0, market_data: Dict = None) -> Dict:
        """Perform comprehensive analysis on a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol
            current_price: Current price
            volume: Current trading volume
            market_data: Additional market data from API
            
        Returns:
            Dictionary with analysis results
        """
        # Update price and volume data
        self.update_price_data(symbol, current_price, volume)
        
        # Calculate metrics
        price_change_1h = self.calculate_price_change(symbol, 1)
        price_change_24h = self.calculate_price_change(symbol, 24)
        price_change_7d = self.calculate_price_change(symbol, 168)
        volatility = self.calculate_volatility(symbol)
        momentum = self.calculate_momentum(symbol)
        
        # Volume analysis
        volume_trend = 0
        volume_spike = False
        if self.enable_volume and volume > 0:
            volume_trend = self.calculate_volume_trend(symbol)
            volume_spike = self.detect_volume_spike(symbol, volume)
        
        # ML prediction
        ml_prediction = None
        ml_confidence = 0
        if self.enable_ml:
            ml_prediction, ml_confidence = self.predict_price_movement(
                symbol, current_price, volume, price_change_24h, momentum, volatility
            )
        
        # Calculate profit potential score (0-100)
        profit_score = self._calculate_profit_score(
            price_change_24h, momentum, volatility, volume_trend, ml_confidence
        )
        
        # Generate recommendation
        # Strategy filters (EMA/RSI/volume/trend)
        ema_fast_period = int(self.strategy_config.get('ema_fast_period', 9))
        ema_slow_period = int(self.strategy_config.get('ema_slow_period', 21))
        rsi_period = int(self.strategy_config.get('rsi_period', 14))
        rsi_min = float(self.strategy_config.get('rsi_min', 45.0))
        rsi_max = float(self.strategy_config.get('rsi_max', 65.0))
        volume_lookback = int(self.strategy_config.get('volume_lookback', 20))
        require_volume_above_avg = bool(self.strategy_config.get('require_volume_above_avg', True))
        require_bullish_trend = bool(self.strategy_config.get('require_bullish_trend', True))

        ema_cross_up, ema_fast, ema_slow = self.evaluate_ema_crossover(symbol, ema_fast_period, ema_slow_period)
        rsi = self.calculate_rsi(symbol, period=rsi_period)
        bullish_trend = self.is_bullish_trend(symbol)
        volume_above_avg = self.is_volume_above_average(symbol, volume, lookback=volume_lookback) if self.enable_volume else None

        # Only require volume filter if configured and we have volume.
        volume_ok = True
        if require_volume_above_avg:
            volume_ok = (volume_above_avg is True) if (self.enable_volume and volume > 0) else False

        trend_ok = True
        if require_bullish_trend:
            trend_ok = (bullish_trend is True)

        rsi_ok = (rsi is not None and rsi_min <= rsi <= rsi_max)

        strategy_buy = (
            (ema_cross_up is True) and
            rsi_ok and
            trend_ok and
            volume_ok
        )

        recommendation = self._generate_recommendation(
            profit_score, price_change_24h, momentum, volatility, volume_spike, strategy_buy=strategy_buy
        )
        
        analysis = {
            'symbol': symbol,
            'current_price': current_price,
            'price_change_1h': round(price_change_1h, 2),
            'price_change_24h': round(price_change_24h, 2),
            'price_change_7d': round(price_change_7d, 2),
            'volatility': round(volatility, 2),
            'momentum': round(momentum, 2),
            'profit_score': round(profit_score, 2),
            'recommendation': recommendation,
            'strategy_buy': bool(strategy_buy),
            'ema_fast': round(ema_fast, 6) if ema_fast is not None else None,
            'ema_slow': round(ema_slow, 6) if ema_slow is not None else None,
            'rsi': round(rsi, 2) if rsi is not None else None,
            'bullish_trend': bullish_trend,
            'volume_above_avg': volume_above_avg,
            'timestamp': datetime.now().isoformat()
        }
        
        # Add volume metrics if enabled
        if self.enable_volume:
            analysis['volume'] = volume
            analysis['volume_trend'] = round(volume_trend, 2)
            analysis['volume_spike'] = volume_spike
        
        # Add ML prediction if enabled
        if self.enable_ml and ml_prediction:
            analysis['ml_prediction'] = ml_prediction
            analysis['ml_confidence'] = round(ml_confidence, 2)
        
        return analysis
    
    def _calculate_profit_score(self, price_change_24h: float, 
                                momentum: float, volatility: float,
                                volume_trend: float = 0, ml_confidence: float = 0) -> float:
        """Calculate profit potential score based on multiple factors.
        
        Returns:
            Score from 0-100
        """
        # Weighted scoring system
        score = 0.0
        
        # Positive momentum is good (25% weight)
        if momentum > 0:
            score += min(momentum, 25)
        
        # Recent positive price change (30% weight)
        if price_change_24h > 0:
            score += min(price_change_24h * 1.5, 30)
        
        # Moderate volatility is good for trading (20% weight)
        # Too low = no opportunity, too high = too risky
        if 2 < volatility < 15:
            score += 20
        elif volatility >= 15:
            score += max(0, 20 - (volatility - 15))
        
        # Volume trend (15% weight)
        if volume_trend > 0:
            score += min(volume_trend * 0.5, 15)
        
        # ML confidence boost (10% weight)
        if ml_confidence > 0:
            score += (ml_confidence / 100) * 10
        
        return max(0, min(score, 100))
    
    def _generate_recommendation(self, profit_score: float, price_change_24h: float,
                                 momentum: float, volatility: float,
                                 volume_spike: bool = False,
                                 strategy_buy: bool = False) -> str:
        """Generate trading recommendation based on analysis.
        
        Returns:
            Recommendation string: STRONG_BUY, BUY, HOLD, SELL, STRONG_SELL
        """
        # Strategy (EMA/RSI/volume/trend) overrides to a clear buy
        if strategy_buy:
            return "STRONG_BUY"

        # Volume spike boosts buy signals
        volume_boost = 5 if volume_spike else 0
        adjusted_score = profit_score + volume_boost
        
        if adjusted_score >= 70 and momentum > 5 and price_change_24h > 3:
            return "STRONG_BUY"
        elif adjusted_score >= 50 and momentum > 0:
            return "BUY"
        elif adjusted_score >= 30:
            return "HOLD"
        elif adjusted_score < 20 or price_change_24h < -10:
            return "SELL"
        elif price_change_24h < -20 or momentum < -15:
            return "STRONG_SELL"
        else:
            return "HOLD"
    
    def get_top_opportunities(self, analyses: List[Dict], limit: int = 5) -> List[Dict]:
        """Get top cryptocurrency opportunities sorted by profit score.
        
        Args:
            analyses: List of analysis results from analyze_crypto()
            limit: Number of top opportunities to return
            
        Returns:
            List of top opportunities sorted by profit score
        """
        sorted_analyses = sorted(
            analyses,
            key=lambda x: (1 if x.get('strategy_buy') else 0, x.get('profit_score', 0)),
            reverse=True
        )
        return sorted_analyses[:limit]
