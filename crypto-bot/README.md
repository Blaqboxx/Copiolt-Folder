# 🤖 Crypto Trading Bot with AI Analysis

An intelligent cryptocurrency trading assistant that uses AI to analyze market opportunities and provides multi-channel alerts for buy/sell signals.

## ✨ Features

- **🔍 AI-Powered Analysis**: Analyzes cryptocurrencies using momentum, volatility, and price trends
- **📊 Market Monitoring**: Tracks top 20+ cryptocurrencies via Coinbase API
- **💰 Profit Optimization**: Identifies high-potential trading opportunities
- **⚡ Sell Signals**: Automatic alerts for profit targets, stop losses, and trailing stops
- **📢 Multi-Channel Notifications**:
  - 🖥️ Desktop notifications
  - 📧 Email alerts
  - 📱 SMS alerts (via Twilio)
  - 🔊 Sound alarms
- **📈 Portfolio Tracking**: Monitor your positions and profit/loss in real-time

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- Coinbase account with API credentials
- (Optional) Gmail account for email alerts
- (Optional) Twilio account for SMS alerts

### Installation

1. **Clone or download the project**

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure environment**:
   - Copy `.env.example` to `.env`
   - Edit `.env` with your credentials:
     ```env
     # Coinbase API (Required)
     COINBASE_API_KEY=your_api_key_here
     COINBASE_API_SECRET=your_api_secret_here
     
     # Email Notifications (Optional)
     EMAIL_SENDER=your_email@gmail.com
     EMAIL_PASSWORD=your_app_password
     EMAIL_RECIPIENT=recipient@email.com
     
     # SMS Notifications (Optional)
     TWILIO_ACCOUNT_SID=your_twilio_sid
     TWILIO_AUTH_TOKEN=your_twilio_token
     TWILIO_PHONE_FROM=+1234567890
     TWILIO_PHONE_TO=+1234567890
     ```

4. **Run the bot**:
   ```powershell
   python main.py
   ```

### Terminal-first (recommended)

This project runs great from the terminal. The standalone GUI is optional.

- Standard terminal run: `start_bot.bat`
- Discord-only notifications (no desktop/email/sms/sound): `start_bot_discord_only.bat`

To enable Discord alerts, set these in `.env`:

```env
ENABLE_DESKTOP_NOTIFICATIONS=False
ENABLE_EMAIL_ALERTS=False
ENABLE_SMS_ALERTS=False
ENABLE_SOUND_ALERTS=False

ENABLE_DISCORD_NOTIFICATIONS=True
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
```

## 📖 How It Works

### Analysis Pipeline

1. **Data Collection**: Fetches real-time prices from Coinbase API
2. **AI Analysis**: Evaluates each cryptocurrency using:
   - Price momentum (trend direction)
   - Volatility (risk assessment)
   - Recent price changes (1h, 24h, 7d)
   - Profit potential score (0-100)
3. **Signal Generation**: Produces recommendations:
   - STRONG_BUY (score ≥70)
   - BUY (score ≥50)
   - HOLD (score ≥30)
   - SELL (score <30)
   - STRONG_SELL (major losses)

### Sell Signal Triggers

The bot monitors your portfolio and alerts you when:
- **Profit Target**: Gain reaches threshold (default: +10%)
- **Stop Loss**: Loss reaches threshold (default: -5%)
- **Trailing Stop**: Price drops 5% from peak

### Notification Priority

- **🔴 CRITICAL**: Stop losses, major losses (Email + SMS + Desktop + Sound)
- **🟠 HIGH**: Profit targets, strong buy signals (Email + Desktop + Sound)
- **🟡 NORMAL**: Regular buy opportunities (Desktop + Sound)
- **⚪ LOW**: Bot status updates (Desktop only)

## 🎯 Usage Examples

### Monitoring Markets

The bot automatically scans every 5 minutes (configurable). You'll see:

```
📊 TOP OPPORTUNITIES:
1. BTC    $45,234.00 | Score:  78.5 | 24h: +3.45% | Momentum: +12.30 | STRONG_BUY
2. ETH    $2,891.50  | Score:  72.1 | 24h: +2.10% | Momentum:  +8.45 | BUY
3. SOL    $98.75     | Score:  65.3 | 24h: +5.20% | Momentum: +15.20 | BUY
```

### Adding Portfolio Positions

To track your holdings and get sell signals, manually add positions via Python:

```python
from src.portfolio_tracker import PortfolioTracker
from pathlib import Path

tracker = PortfolioTracker(Path('data'), profit_threshold=10.0, stop_loss_threshold=-5.0)
tracker.add_position('BTC', entry_price=43000.00, amount=0.1, notes="Bought on dip")
```

### Sell Signal Example

When a sell signal is triggered:

```
⚠️  SELL SIGNALS DETECTED:
BTC    | Entry: $43,000.00 | Current: $47,300.00 | P/L: +10.00% | Profit target reached
```

You'll receive notifications via all enabled channels!

## ⚙️ Configuration

Edit `.env` to customize:

```env
# Trading Settings
PROFIT_THRESHOLD=10.0           # Sell when profit reaches 10%
STOP_LOSS_THRESHOLD=-5.0        # Sell when loss reaches -5%
CHECK_INTERVAL=300              # Check every 5 minutes (300 seconds)
TOP_COINS_TO_ANALYZE=20         # Monitor top 20 coins

# Enable/Disable Notifications
ENABLE_DESKTOP_NOTIFICATIONS=True
ENABLE_EMAIL_ALERTS=True
ENABLE_SMS_ALERTS=True
ENABLE_SOUND_ALERTS=True
```

## 📁 Project Structure

```
crypto-trading-bot/
├── main.py                 # Main bot entry point
├── requirements.txt        # Python dependencies
├── .env.example           # Configuration template
├── src/
│   ├── config.py          # Configuration management
│   ├── coinbase_client.py # Coinbase API integration
│   ├── ai_analyzer.py     # AI analysis engine
│   ├── notifier.py        # Multi-channel notifications
│   └── portfolio_tracker.py # Portfolio & sell signals
├── data/                  # Price history & portfolio data
└── logs/                  # Application logs
```

## 🔐 Getting API Credentials

### Coinbase API

1. Go to [Coinbase Developer Platform](https://www.coinbase.com/settings/api)
2. Create new API key
3. Save the API Key and Secret

### Gmail (for Email Alerts)

1. Enable 2-factor authentication
2. Generate [App Password](https://myaccount.google.com/apppasswords)
3. Use app password in `.env`

### Twilio (for SMS Alerts)

1. Sign up at [Twilio](https://www.twilio.com/try-twilio)
2. Get Account SID and Auth Token
3. Get a phone number
4. Add credentials to `.env`

## ⚠️ Disclaimer

**This bot is for educational and informational purposes only.**

- Does NOT execute trades automatically
- Does NOT provide financial advice
- Cryptocurrency trading is risky
- Always do your own research (DYOR)
- Only invest what you can afford to lose

## 🛠️ Development

### Running Tests

```powershell
# Run the bot in test mode
python main.py
```

### Viewing Logs

Logs are stored in `logs/` directory with daily rotation.

## 🤝 Contributing

Feel free to fork this project and customize it for your needs!

## 📄 License

MIT License - feel free to use and modify as needed.

## 🆘 Troubleshooting

### "Configuration errors: COINBASE_API_KEY is not set"
- Make sure you copied `.env.example` to `.env`
- Add your Coinbase API credentials

### Desktop notifications not working
- On Windows, make sure notifications are enabled in Settings
- Try running as administrator

### Email alerts failing
- Use Gmail App Password, not regular password
- Check SMTP settings match your email provider

### SMS not sending
- Verify Twilio credentials
- Check phone numbers include country code (+1 for US)
- Ensure Twilio account has credits

---

Made with ❤️ for crypto enthusiasts
