"""Mobile-friendly web interface for crypto trading bot."""
from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import sys
from pathlib import Path
import threading
import time

from src.config import Config
from src.coinbase_client import CoinbaseClient
from src.cdp_wallet_client import CDPWalletClient


def _runtime_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _coerce_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return None


def _update_env_file(env_path: Path, updates: dict[str, str]) -> None:
    env_path.parent.mkdir(parents=True, exist_ok=True)
    existing_lines: list[str] = []
    if env_path.exists():
        existing_lines = env_path.read_text(encoding="utf-8").splitlines()

    remaining = dict(updates)
    new_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue

        key, _ = line.split("=", 1)
        key = key.strip()
        if key in remaining:
            new_lines.append(f"{key}={remaining.pop(key)}")
        else:
            new_lines.append(line)

    if remaining:
        if new_lines and new_lines[-1].strip() != "":
            new_lines.append("")
        new_lines.append("# Updated via GUI")
        for key, value in remaining.items():
            new_lines.append(f"{key}={value}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _resource_path(relative: str) -> Path:
    """Return the absolute path to a resource.

    Supports normal execution and PyInstaller onefile/onedir mode.
    """
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


app = Flask(__name__, template_folder=str(_resource_path("templates")))
app.config['SECRET_KEY'] = 'crypto-bot-secret-key'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

_bot_lock = threading.Lock()
_bot_thread = None
_bot_instance = None

_wallet_cache = None
_wallet_cache_ts = 0.0
_wallet_cache_ttl = 30.0

# Global bot state
bot_state = {
    'running': False,
    'last_analysis': [],
    'portfolio': {},
    'trade_history': [],
    'stats': {}
}

@app.route('/')
def index():
    """Serve main dashboard."""
    return render_template('dashboard.html')


@app.route('/favicon.ico')
def favicon():
    return ("", 204)

@app.route('/api/status')
def get_status():
    """Get bot status."""
    return jsonify({
        'running': bot_state['running'],
        'stats': bot_state['stats']
    })

@app.route('/api/analysis')
def get_analysis():
    """Get latest market analysis."""
    return jsonify(bot_state['last_analysis'])

@app.route('/api/portfolio')
def get_portfolio():
    """Get portfolio holdings."""
    return jsonify(bot_state['portfolio'])

@app.route('/api/trades')
def get_trades():
    """Get trade history."""
    return jsonify(bot_state['trade_history'][-50:])  # Last 50 trades


@app.route('/api/wallet')
def get_wallet():
    """Get live Coinbase wallet holdings (read-only, safe fields)."""
    global _wallet_cache, _wallet_cache_ts
    now = time.time()
    if _wallet_cache is not None and (now - _wallet_cache_ts) < _wallet_cache_ttl:
        return jsonify(_wallet_cache)

    try:
        api_key = getattr(Config, 'COINBASE_API_KEY', None)
        api_secret = getattr(Config, 'COINBASE_API_SECRET', None)
        if not api_key or not api_secret:
            payload = {'success': False, 'message': 'Coinbase API credentials not configured', 'holdings': []}
            _wallet_cache = payload
            _wallet_cache_ts = now
            return jsonify(payload)

        wallet_client = CDPWalletClient(api_key, api_secret)
        balances = wallet_client.get_held_symbols(exclude=())  # symbol -> qty
        symbols = sorted(balances.keys())

        prices = {}
        symbols_for_pricing = [s for s in symbols if s != 'USD']
        if symbols_for_pricing:
            cb = CoinbaseClient(api_key, api_secret)
            prices = cb.batch_get_prices(symbols_for_pricing)  # symbol -> usd

        holdings = []
        total_usd = 0.0
        for sym in symbols:
            try:
                qty = float(balances.get(sym) or 0)
            except Exception:
                qty = 0.0
            price = 1.0 if sym == 'USD' else float(prices.get(sym) or 0)
            usd_value = float(qty * price)
            total_usd += usd_value
            holdings.append({
                'symbol': sym,
                'quantity': qty,
                'price_usd': price,
                'usd_value': usd_value,
            })

        holdings.sort(key=lambda x: x.get('usd_value', 0), reverse=True)
        payload = {
            'success': True,
            'total_usd': total_usd,
            'holdings': holdings,
        }
        _wallet_cache = payload
        _wallet_cache_ts = now
        return jsonify(payload)
    except Exception as e:
        payload = {'success': False, 'message': str(e), 'holdings': []}
        _wallet_cache = payload
        _wallet_cache_ts = now
        return jsonify(payload)

@app.route('/api/config', methods=['GET', 'POST'])
def config_api():
    """Get/update bot configuration (safe fields only)."""
    if request.method == 'GET':
        return jsonify({
            'auto_trading': Config.AUTO_TRADING_ENABLED,
            'max_trade_amount': Config.MAX_TRADE_AMOUNT,
            'daily_limit': Config.DAILY_TRADE_LIMIT,
            'min_confidence': Config.MIN_CONFIDENCE_SCORE,
            'check_interval': Config.CHECK_INTERVAL,
            'enable_desktop_notifications': getattr(Config, 'ENABLE_DESKTOP_NOTIFICATIONS', None),
            'enable_discord_notifications': getattr(Config, 'ENABLE_DISCORD_NOTIFICATIONS', None),
            'discord_webhook_configured': bool(getattr(Config, 'DISCORD_WEBHOOK_URL', '') or ''),
            'analyze_wallet_holdings': getattr(Config, 'ANALYZE_WALLET_HOLDINGS', None),
            'wallet_min_usd_value': getattr(Config, 'WALLET_MIN_USD_VALUE', None),
            'wallet_symbols_only': getattr(Config, 'WALLET_SYMBOLS_ONLY', None),
            'wallet_prioritize': getattr(Config, 'WALLET_PRIORITIZE', None),
            'coingecko_snapshot_cache_seconds': getattr(Config, 'COINGECKO_MARKET_SNAPSHOT_CACHE_SECONDS', None),
        })

    payload = request.get_json(silent=True) or {}
    updates_env: dict[str, str] = {}
    applied: dict[str, object] = {}

    try:
        if 'auto_trading' in payload:
            coerced = _coerce_bool(payload.get('auto_trading'))
            if coerced is None:
                return jsonify({'success': False, 'message': 'auto_trading must be boolean'}), 400
            Config.AUTO_TRADING_ENABLED = bool(coerced)
            updates_env['AUTO_TRADING_ENABLED'] = 'true' if Config.AUTO_TRADING_ENABLED else 'false'
            applied['auto_trading'] = Config.AUTO_TRADING_ENABLED

        if 'check_interval' in payload:
            interval = int(payload.get('check_interval'))
            if interval < 10 or interval > 3600:
                return jsonify({'success': False, 'message': 'check_interval must be 10..3600 seconds'}), 400
            Config.CHECK_INTERVAL = interval
            updates_env['CHECK_INTERVAL'] = str(interval)
            applied['check_interval'] = interval

        if 'max_trade_amount' in payload:
            max_trade = float(payload.get('max_trade_amount'))
            if max_trade <= 0 or max_trade > 1_000_000:
                return jsonify({'success': False, 'message': 'max_trade_amount out of range'}), 400
            Config.MAX_TRADE_AMOUNT = max_trade
            updates_env['MAX_TRADE_AMOUNT'] = str(max_trade)
            applied['max_trade_amount'] = max_trade

        if 'daily_limit' in payload:
            daily = float(payload.get('daily_limit'))
            if daily <= 0 or daily > 10_000_000:
                return jsonify({'success': False, 'message': 'daily_limit out of range'}), 400
            Config.DAILY_TRADE_LIMIT = daily
            updates_env['DAILY_TRADE_LIMIT'] = str(daily)
            applied['daily_limit'] = daily

        if 'min_confidence' in payload:
            mc = float(payload.get('min_confidence'))
            if mc < 0 or mc > 100:
                return jsonify({'success': False, 'message': 'min_confidence must be 0..100'}), 400
            Config.MIN_CONFIDENCE_SCORE = mc
            updates_env['MIN_CONFIDENCE_SCORE'] = str(mc)
            applied['min_confidence'] = mc

        if hasattr(Config, 'ENABLE_DESKTOP_NOTIFICATIONS') and 'enable_desktop_notifications' in payload:
            coerced = _coerce_bool(payload.get('enable_desktop_notifications'))
            if coerced is None:
                return jsonify({'success': False, 'message': 'enable_desktop_notifications must be boolean'}), 400
            Config.ENABLE_DESKTOP_NOTIFICATIONS = bool(coerced)
            updates_env['ENABLE_DESKTOP_NOTIFICATIONS'] = 'true' if Config.ENABLE_DESKTOP_NOTIFICATIONS else 'false'
            applied['enable_desktop_notifications'] = Config.ENABLE_DESKTOP_NOTIFICATIONS

        if hasattr(Config, 'ENABLE_DISCORD_NOTIFICATIONS') and 'enable_discord_notifications' in payload:
            coerced = _coerce_bool(payload.get('enable_discord_notifications'))
            if coerced is None:
                return jsonify({'success': False, 'message': 'enable_discord_notifications must be boolean'}), 400
            Config.ENABLE_DISCORD_NOTIFICATIONS = bool(coerced)
            updates_env['ENABLE_DISCORD_NOTIFICATIONS'] = 'true' if Config.ENABLE_DISCORD_NOTIFICATIONS else 'false'
            applied['enable_discord_notifications'] = Config.ENABLE_DISCORD_NOTIFICATIONS

        if hasattr(Config, 'DISCORD_WEBHOOK_URL') and 'discord_webhook_url' in payload:
            v = payload.get('discord_webhook_url')
            if v is None:
                pass
            elif not isinstance(v, str):
                return jsonify({'success': False, 'message': 'discord_webhook_url must be a string'}), 400
            else:
                url = v.strip()
                if url and not (url.startswith('https://') or url.startswith('http://')):
                    return jsonify({'success': False, 'message': 'discord_webhook_url must start with http(s)://'}), 400
                if len(url) > 500:
                    return jsonify({'success': False, 'message': 'discord_webhook_url too long'}), 400
                Config.DISCORD_WEBHOOK_URL = url
                updates_env['DISCORD_WEBHOOK_URL'] = url
                applied['discord_webhook_configured'] = bool(url)

        if hasattr(Config, 'ANALYZE_WALLET_HOLDINGS') and 'analyze_wallet_holdings' in payload:
            coerced = _coerce_bool(payload.get('analyze_wallet_holdings'))
            if coerced is None:
                return jsonify({'success': False, 'message': 'analyze_wallet_holdings must be boolean'}), 400
            Config.ANALYZE_WALLET_HOLDINGS = bool(coerced)
            updates_env['ANALYZE_WALLET_HOLDINGS'] = 'true' if Config.ANALYZE_WALLET_HOLDINGS else 'false'
            applied['analyze_wallet_holdings'] = Config.ANALYZE_WALLET_HOLDINGS

        if hasattr(Config, 'WALLET_SYMBOLS_ONLY') and 'wallet_symbols_only' in payload:
            coerced = _coerce_bool(payload.get('wallet_symbols_only'))
            if coerced is None:
                return jsonify({'success': False, 'message': 'wallet_symbols_only must be boolean'}), 400
            Config.WALLET_SYMBOLS_ONLY = bool(coerced)
            updates_env['WALLET_SYMBOLS_ONLY'] = 'true' if Config.WALLET_SYMBOLS_ONLY else 'false'
            applied['wallet_symbols_only'] = Config.WALLET_SYMBOLS_ONLY

        if hasattr(Config, 'WALLET_PRIORITIZE') and 'wallet_prioritize' in payload:
            coerced = _coerce_bool(payload.get('wallet_prioritize'))
            if coerced is None:
                return jsonify({'success': False, 'message': 'wallet_prioritize must be boolean'}), 400
            Config.WALLET_PRIORITIZE = bool(coerced)
            updates_env['WALLET_PRIORITIZE'] = 'true' if Config.WALLET_PRIORITIZE else 'false'
            applied['wallet_prioritize'] = Config.WALLET_PRIORITIZE

        if hasattr(Config, 'WALLET_MIN_USD_VALUE') and 'wallet_min_usd_value' in payload:
            v = float(payload.get('wallet_min_usd_value'))
            if v < 0 or v > 1_000_000:
                return jsonify({'success': False, 'message': 'wallet_min_usd_value out of range'}), 400
            Config.WALLET_MIN_USD_VALUE = v
            updates_env['WALLET_MIN_USD_VALUE'] = str(v)
            applied['wallet_min_usd_value'] = v

        if hasattr(Config, 'COINGECKO_MARKET_SNAPSHOT_CACHE_SECONDS') and 'coingecko_snapshot_cache_seconds' in payload:
            v = int(payload.get('coingecko_snapshot_cache_seconds'))
            if v < 0 or v > 86_400:
                return jsonify({'success': False, 'message': 'coingecko_snapshot_cache_seconds out of range'}), 400
            Config.COINGECKO_MARKET_SNAPSHOT_CACHE_SECONDS = v
            updates_env['COINGECKO_MARKET_SNAPSHOT_CACHE_SECONDS'] = str(v)
            applied['coingecko_snapshot_cache_seconds'] = v

    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': 'Invalid value type'}), 400

    if updates_env:
        env_path = _runtime_dir() / '.env'
        _update_env_file(env_path, updates_env)

    return jsonify({
        'success': True,
        'applied': applied,
        'message': 'Saved. Some settings may require restarting the bot/GUI to take effect.'
    })

@app.route('/api/start', methods=['POST'])
def start_bot():
    """Start the bot."""
    global _bot_thread, _bot_instance
    from main import CryptoTradingBot

    with _bot_lock:
        if _bot_thread is not None and _bot_thread.is_alive():
            bot_state['running'] = True
            socketio.emit('bot_status', {'running': True})
            return jsonify({'success': True, 'message': 'Bot already running'})

        try:
            _bot_instance = CryptoTradingBot(ui_callback=update_bot_state)
        except Exception as e:
            bot_state['running'] = False
            socketio.emit('bot_status', {'running': False})
            return jsonify({'success': False, 'message': f'Failed to start bot: {e}'}), 500

        def _run():
            try:
                _bot_instance.start()
            finally:
                bot_state['running'] = False
                socketio.emit('bot_status', {'running': False})

        _bot_thread = threading.Thread(target=_run, daemon=True)
        bot_state['running'] = True
        socketio.emit('bot_status', {'running': True})
        _bot_thread.start()

    return jsonify({'success': True, 'message': 'Bot started'})

@app.route('/api/stop', methods=['POST'])
def stop_bot():
    """Stop the bot."""
    global _bot_thread, _bot_instance
    with _bot_lock:
        if _bot_instance is not None:
            try:
                _bot_instance.stop()
            except Exception:
                pass

        bot_state['running'] = False
        socketio.emit('bot_status', {'running': False})

        if _bot_thread is not None and _bot_thread.is_alive():
            try:
                _bot_thread.join(timeout=2)
            except Exception:
                pass

    return jsonify({'success': True, 'message': 'Stop requested'})

@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    emit('bot_status', {'running': bot_state['running']})
    emit('analysis_update', bot_state['last_analysis'])

def update_bot_state(analysis=None, portfolio=None, trade=None, stats=None):
    """Update bot state and notify clients."""
    if analysis is not None:
        bot_state['last_analysis'] = analysis
        socketio.emit('analysis_update', analysis)
    
    if portfolio is not None:
        bot_state['portfolio'] = portfolio
        socketio.emit('portfolio_update', portfolio)
    
    if trade is not None:
        bot_state['trade_history'].append(trade)
        socketio.emit('trade_update', trade)
    
    if stats is not None:
        bot_state['stats'] = stats
        socketio.emit('stats_update', stats)

def run_web_server(host='0.0.0.0', port=5000):
    """Run web server."""
    print(f"""
    ╔════════════════════════════════════════════════════════════╗
    ║       🌐 CRYPTO BOT WEB INTERFACE STARTING 🌐             ║
    ╚════════════════════════════════════════════════════════════╝
    
    📱 Access from your phone or computer:
    
    Local:    http://localhost:{port}
    Network:  http://YOUR_IP_ADDRESS:{port}
    
    To access from phone:
    1. Make sure phone is on same WiFi network
    2. Find your computer's IP address:
       - Windows: ipconfig | findstr IPv4
       - Mac/Linux: ifconfig | grep inet
    3. Open browser on phone and go to: http://YOUR_IP:{port}
    
    Press Ctrl+C to stop server
    """)
    
    socketio.run(app, host=host, port=port, allow_unsafe_werkzeug=True)

if __name__ == '__main__':
    run_web_server()
