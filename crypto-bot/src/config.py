"""Configuration management for the crypto trading bot."""
import os
import sys
from dotenv import load_dotenv
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return str(v).strip().lower() in ("1", "true", "yes", "y", "on")

# Load environment variables
def _default_env_path() -> Path:
    # When packaged, prefer .env next to the exe.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / ".env"
    # When running from source, prefer .env in project root.
    return Path(__file__).resolve().parent.parent / ".env"


load_dotenv(dotenv_path=_default_env_path(), override=False)


class Config:
    """Application configuration."""
    
    # Coinbase API
    COINBASE_API_KEY = os.getenv('COINBASE_API_KEY', '')
    COINBASE_API_SECRET = os.getenv('COINBASE_API_SECRET', '')
    
    # Additional data sources
    COINMARKETCAP_API_KEY = os.getenv('COINMARKETCAP_API_KEY', '')
    WORLDCOININDEX_API_KEY = os.getenv('WORLDCOININDEX_API_KEY', '')
    
    # Email settings
    EMAIL_SENDER = os.getenv('EMAIL_SENDER', '')
    EMAIL_PASSWORD = os.getenv('EMAIL_PASSWORD', '')
    EMAIL_RECIPIENT = os.getenv('EMAIL_RECIPIENT', '')
    SMTP_SERVER = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.getenv('SMTP_PORT', 587))
    
    # SMS settings (Twilio)
    TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID', '')
    TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN', '')
    TWILIO_PHONE_FROM = os.getenv('TWILIO_PHONE_FROM', '')
    TWILIO_PHONE_TO = os.getenv('TWILIO_PHONE_TO', '')
    
    # Trading settings
    # Backwards compatible: if PROFIT_THRESHOLD/STOP_LOSS_THRESHOLD are set, prefer them.
    # Otherwise, fall back to TAKE_PROFIT_PERCENT / STOP_LOSS_PERCENT defaults.
    _profit_threshold_env = os.getenv('PROFIT_THRESHOLD')
    _stop_loss_threshold_env = os.getenv('STOP_LOSS_THRESHOLD')

    TAKE_PROFIT_PERCENT = float(os.getenv('TAKE_PROFIT_PERCENT', 1.0))
    STOP_LOSS_PERCENT = float(os.getenv('STOP_LOSS_PERCENT', 0.5))

    PROFIT_THRESHOLD = float(_profit_threshold_env) if _profit_threshold_env is not None else TAKE_PROFIT_PERCENT
    STOP_LOSS_THRESHOLD = float(_stop_loss_threshold_env) if _stop_loss_threshold_env is not None else -abs(STOP_LOSS_PERCENT)

    MAX_HOLD_MINUTES = int(os.getenv('MAX_HOLD_MINUTES', 45))
    REENTRY_COOLDOWN_MINUTES = int(os.getenv('REENTRY_COOLDOWN_MINUTES', 20))
    TRAILING_STOP_ENABLED = _env_bool('TRAILING_STOP_ENABLED', False)
    TRAILING_STOP_DROP_PERCENT = float(os.getenv('TRAILING_STOP_DROP_PERCENT', 5.0))

    ACCOUNT_SIZE_USD = float(os.getenv('ACCOUNT_SIZE_USD', 1000.0))
    RISK_PER_TRADE_PERCENT = float(os.getenv('RISK_PER_TRADE_PERCENT', 1.0))
    LEVERAGE = float(os.getenv('LEVERAGE', 2.0))

    CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL', 300))
    TOP_COINS_TO_ANALYZE = int(os.getenv('TOP_COINS_TO_ANALYZE', 20))

    # Wallet/holdings scan settings (Coinbase authenticated accounts)
    ANALYZE_WALLET_HOLDINGS = _env_bool('ANALYZE_WALLET_HOLDINGS', True)
    WALLET_MIN_USD_VALUE = float(os.getenv('WALLET_MIN_USD_VALUE', 5.0))
    WALLET_SYMBOLS_ONLY = _env_bool('WALLET_SYMBOLS_ONLY', False)
    WALLET_PRIORITIZE = _env_bool('WALLET_PRIORITIZE', True)

    # CoinGecko markets snapshot caching (helps avoid 429 rate limits)
    COINGECKO_MARKET_SNAPSHOT_CACHE_SECONDS = int(os.getenv('COINGECKO_MARKET_SNAPSHOT_CACHE_SECONDS', 600))
    
    # Alert settings
    ENABLE_DESKTOP_NOTIFICATIONS = _env_bool('ENABLE_DESKTOP_NOTIFICATIONS', True)
    ENABLE_EMAIL_ALERTS = _env_bool('ENABLE_EMAIL_ALERTS', True)
    ENABLE_SMS_ALERTS = _env_bool('ENABLE_SMS_ALERTS', True)
    ENABLE_SOUND_ALERTS = _env_bool('ENABLE_SOUND_ALERTS', True)
    ENABLE_SELL_SIGNAL_NOTIFICATIONS = _env_bool('ENABLE_SELL_SIGNAL_NOTIFICATIONS', False)

    # Discord notifications (optional)
    ENABLE_DISCORD_NOTIFICATIONS = _env_bool('ENABLE_DISCORD_NOTIFICATIONS', False)
    DISCORD_WEBHOOK_URL = os.getenv('DISCORD_WEBHOOK_URL', '')
    
    # Trading settings
    AUTO_TRADING_ENABLED = _env_bool('AUTO_TRADING_ENABLED', False)
    RECOMMENDATION_ONLY = _env_bool('RECOMMENDATION_ONLY', True)
    MAX_TRADE_AMOUNT = float(os.getenv('MAX_TRADE_AMOUNT', 100.0))
    DAILY_TRADE_LIMIT = float(os.getenv('DAILY_TRADE_LIMIT', 500.0))
    MIN_CONFIDENCE_SCORE = float(os.getenv('MIN_CONFIDENCE_SCORE', 75.0))
    MAX_POSITION_SIZE = float(os.getenv('MAX_POSITION_SIZE', 0.20))
    REQUIRE_VOLUME_CONFIRMATION = _env_bool('REQUIRE_VOLUME_CONFIRMATION', True)
    
    # SAFETY LOCKS
    ALLOW_WITHDRAWALS = _env_bool('ALLOW_WITHDRAWALS', False)
    ALLOW_DEPOSITS = _env_bool('ALLOW_DEPOSITS', False)
    TRADING_ONLY_MODE = _env_bool('TRADING_ONLY_MODE', True)
    
    # Analysis Categories
    ANALYZE_TRENDING = _env_bool('ANALYZE_TRENDING', True)
    ANALYZE_NEW_LAUNCHES = _env_bool('ANALYZE_NEW_LAUNCHES', True)
    ANALYZE_TOP_GAINERS = _env_bool('ANALYZE_TOP_GAINERS', True)
    ANALYZE_TOP_MARKET_CAP = _env_bool('ANALYZE_TOP_MARKET_CAP', True)

    # Strategy filters (EMA/RSI/volume/trend)
    USE_STRATEGY_SIGNALS_ONLY = _env_bool('USE_STRATEGY_SIGNALS_ONLY', True)
    EMA_FAST_PERIOD = int(os.getenv('EMA_FAST_PERIOD', 9))
    EMA_SLOW_PERIOD = int(os.getenv('EMA_SLOW_PERIOD', 21))
    RSI_PERIOD = int(os.getenv('RSI_PERIOD', 14))
    RSI_MIN = float(os.getenv('RSI_MIN', 45.0))
    RSI_MAX = float(os.getenv('RSI_MAX', 65.0))
    VOLUME_LOOKBACK = int(os.getenv('VOLUME_LOOKBACK', 20))
    REQUIRE_VOLUME_ABOVE_AVG = _env_bool('REQUIRE_VOLUME_ABOVE_AVG', True)
    REQUIRE_BULLISH_TREND = _env_bool('REQUIRE_BULLISH_TREND', True)

    # Paper trading (simulated positions; no real orders)
    PAPER_TRADING_ENABLED = _env_bool('PAPER_TRADING_ENABLED', True)
    
    # AI/ML settings
    ENABLE_ML_PREDICTIONS = _env_bool('ENABLE_ML_PREDICTIONS', True)
    ENABLE_VOLUME_ANALYSIS = _env_bool('ENABLE_VOLUME_ANALYSIS', True)
    PATTERN_RECOGNITION = _env_bool('PATTERN_RECOGNITION', True)
    
    # Directories
    BASE_DIR = Path(__file__).parent.parent
    DATA_DIR = BASE_DIR / 'data'
    LOGS_DIR = BASE_DIR / 'logs'
    
    @classmethod
    def validate(cls):
        """Validate that required configuration is present."""
        errors = []
        
        if not cls.COINBASE_API_KEY:
            errors.append("COINBASE_API_KEY is not set")
        if not cls.COINBASE_API_SECRET:
            errors.append("COINBASE_API_SECRET is not set")
            
        if cls.ENABLE_EMAIL_ALERTS:
            if not cls.EMAIL_SENDER or not cls.EMAIL_PASSWORD:
                errors.append("Email credentials not configured")
                
        if cls.ENABLE_SMS_ALERTS:
            if not cls.TWILIO_ACCOUNT_SID or not cls.TWILIO_AUTH_TOKEN:
                errors.append("Twilio SMS credentials not configured")

        if cls.ENABLE_DISCORD_NOTIFICATIONS:
            if not cls.DISCORD_WEBHOOK_URL:
                errors.append("Discord webhook not configured")
        
        return errors
