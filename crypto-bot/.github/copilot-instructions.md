# AI Coding Agent Instructions

## Project Overview
Python-based cryptocurrency trading bot that analyzes market opportunities using AI and provides multi-channel notifications for buy/sell signals. The bot monitors Coinbase markets, tracks portfolio positions, and alerts users via desktop notifications, email, SMS, and sound alarms.

## Architecture & Components

### Core System Flow
```
main.py → CoinbaseClient → CryptoAnalyzer → NotificationManager
                ↓
         PortfolioTracker → Sell Signals → Multi-Channel Alerts
```

### Key Modules

1. **[main.py](../main.py)** - Bot orchestrator
   - Main event loop runs every `CHECK_INTERVAL` seconds
   - Coordinates all modules in sequence: fetch prices → analyze → check signals → notify
   - Uses colorama for colored terminal output on Windows
   - Exception handling with loguru for comprehensive logging

2. **[src/coinbase_client.py](../src/coinbase_client.py)** - API integration
   - Wraps Coinbase API v2 public endpoints (no auth required for price data)
   - Key methods: `get_spot_price()`, `batch_get_prices()`, `get_market_data()`
   - Rate limiting: 0.1s delay between batch requests
   - Returns None on API errors, never raises exceptions

3. **[src/ai_analyzer.py](../src/ai_analyzer.py)** - AI analysis engine
   - Stores 30-day price history in `data/price_history.json`
   - Calculates: price changes (1h/24h/7d), volatility (std dev of returns), momentum (trend score)
   - Profit scoring algorithm: 30% momentum + 40% price change + 30% volatility balance
   - Recommendations: STRONG_BUY (≥70), BUY (≥50), HOLD (≥30), SELL (<30), STRONG_SELL (<20 or <-20% change)

4. **[src/notifier.py](../src/notifier.py)** - Notification system
   - **Desktop**: Uses plyer library (cross-platform)
   - **Email**: SMTP with HTML formatting, priority-based filtering
   - **SMS**: Twilio integration, critical alerts only
   - **Sound**: winsound.Beep() with frequency/duration mapped to priority
   - Priority levels determine channel activation (critical = all channels)

5. **[src/portfolio_tracker.py](../src/portfolio_tracker.py)** - Position tracking
   - Stores positions in `data/portfolio.json` with entry price, amount, timestamps
   - Tracks highest/lowest prices for trailing stop calculations
   - Sell signal types: profit_target, stop_loss (both configurable), trailing_stop (5% from peak)
   - Alert deduplication: `alerts_sent` array prevents repeat notifications

6. **[src/config.py](../src/config.py)** - Configuration management
   - Loads from `.env` file using python-dotenv
   - Validation on startup checks required API keys
   - All thresholds and intervals configurable via environment variables

## Development Workflows

### Running the Bot
```powershell
# Standard operation
python main.py

# Stop with Ctrl+C (gracefully handles KeyboardInterrupt)
```

### Testing Without API Keys
- Coinbase public endpoints don't require authentication for price data
- For testing, use placeholder values in `.env` - the bot will use public endpoints
- Email/SMS can be disabled via ENABLE_* flags

### Data Persistence
- `data/price_history.json` - Historical price data (30-day rolling window)
- `data/portfolio.json` - Active positions with tracking metadata
- `logs/bot_YYYY-MM-DD.log` - Daily rotated logs (30-day retention, gzipped)

### Adding New Cryptocurrencies
Edit [coinbase_client.py](../src/coinbase_client.py#L63-L69) `get_top_cryptocurrencies()` list:
```python
top_coins = ['BTC', 'ETH', 'SOL', 'NEW_COIN']  # Add symbols here
```

## Project-Specific Patterns

### Error Handling Convention
- API clients return `None` or `{}` on errors, never raise exceptions
- Main loop catches all exceptions, logs them, sends error notification, continues running
- Use `logger.error()` for expected errors, `logger.exception()` for unexpected

### Configuration Pattern
```python
from config import Config

# Access via class attributes (validated on import)
if Config.ENABLE_SMS_ALERTS:
    send_sms()
```

### Notification Usage
```python
# Simple notification
notifier.send_notification("Title", "Message", priority="high")

# Specialized helpers
notifier.notify_buy_opportunity(symbol, price, score, recommendation)
notifier.notify_sell_signal(symbol, entry, current, profit_pct, reason)
```

### Portfolio Operations
```python
# Add position (manual tracking)
portfolio.add_position('BTC', entry_price=45000, amount=0.5)

# Check all positions for sell signals
sell_signals = portfolio.check_sell_signals(current_prices)

# Get summary with P/L
summary = portfolio.get_portfolio_summary(current_prices)
```

## Critical Conventions

### Windows-Specific
- Uses `winsound.Beep()` for sound alerts (Windows only)
- Uses `colorama.init()` for colored terminal output on Windows
- Paths use `Path` objects from pathlib for cross-platform compatibility

### Time Handling
- All timestamps stored as Unix epoch floats (`datetime.now().timestamp()`)
- ISO format strings for human-readable display (`datetime.now().isoformat()`)
- Timedelta calculations for period-based queries (e.g., 24h price change)

### Price Formatting
- Display prices with commas and 2 decimals: `f"${price:,.2f}"`
- Percentages with sign and 2 decimals: `f"{pct:+.2f}%"`
- Always include sign for profit/loss percentages

### JSON Data Files
- Always use `indent=2` for human-readable files
- Wrap file operations in try/except, log errors but don't crash
- Load with default empty dict/list if file missing

## Integration Points

### Coinbase API
- Base URL: `https://api.coinbase.com/v2`
- No authentication for public price endpoints
- Rate limits: ~10 requests/second (bot implements 0.1s delay)
- Trading pairs format: `BTC-USD`, `ETH-USD`

### External Services
- **SMTP**: Port 587 with STARTTLS (Gmail default)
- **Twilio**: REST API via official SDK
- **Plyer**: Cross-platform notification abstraction

## Common Debugging Commands

```powershell
# View real-time logs
Get-Content logs\bot_*.log -Wait -Tail 50

# Check portfolio data
Get-Content data\portfolio.json | ConvertFrom-Json

# Check price history
Get-Content data\price_history.json | ConvertFrom-Json

# Test notifications manually
python -c "from src.notifier import NotificationManager; from src.config import Config; NotificationManager(Config).send_notification('Test', 'Hello')"
```

## Extension Guidelines

### Adding New Notification Channels
1. Add channel-specific method to `NotificationManager` class
2. Add enable flag to `.env.example` and `Config` class
3. Update `send_notification()` to include new channel
4. Update README notification table

### Adding New Technical Indicators
1. Add calculation method to `CryptoAnalyzer` class
2. Include in `analyze_crypto()` return dictionary
3. Update `_calculate_profit_score()` weighting if relevant
4. Document in analysis results display

### Modifying Sell Signal Logic
1. Edit `_evaluate_sell_signal()` in [portfolio_tracker.py](../src/portfolio_tracker.py#L134)
2. Add new signal_type to alerts_sent tracking
3. Update notification priority mapping if needed
4. Document new threshold in `.env.example`
