"""Main entry point for the crypto trading bot."""
import argparse
import sys
import time
import threading
from datetime import datetime, timezone
from pathlib import Path
from loguru import logger
from colorama import init, Fore, Style

from src.config import Config
from src.coinbase_client import CoinbaseClient
from src.coingecko_client import CoinGeckoClient
from src.coinmarketcap_client import CoinMarketCapClient
from src.worldcoinindex_client import WorldCoinIndexClient
from src.ai_analyzer import CryptoAnalyzer
from src.notifier import NotificationManager
from src.portfolio_tracker import PortfolioTracker
from src.trade_executor import TradeExecutor
from src.cdp_wallet_client import CDPWalletClient


# Initialize colorama for Windows terminal colors
init(autoreset=True)


class CryptoTradingBot:
    """Main crypto trading bot orchestrator."""
    
    def __init__(self, ui_callback=None):
        """Initialize the bot."""
        # Configure logging
        logger.remove()
        logger.add(
            sys.stdout,
            colorize=True,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
        )
        logger.add(
            Config.LOGS_DIR / "bot_{time}.log",
            rotation="1 day",
            retention="30 days",
            compression="zip"
        )
        
        # Validate configuration
        errors = Config.validate()
        if errors:
            logger.error("Configuration errors:")
            for error in errors:
                logger.error(f"  - {error}")
            raise RuntimeError("Invalid configuration")
        
        # Initialize components
        logger.info("Initializing Crypto Trading Bot...")
        self.config = Config
        self.coinbase = CoinbaseClient(Config.COINBASE_API_KEY, Config.COINBASE_API_SECRET)
        self.coingecko = CoinGeckoClient()
        self.coinmarketcap = CoinMarketCapClient(Config.COINMARKETCAP_API_KEY) if Config.COINMARKETCAP_API_KEY else None
        self.worldcoinindex = WorldCoinIndexClient(Config.WORLDCOININDEX_API_KEY) if Config.WORLDCOININDEX_API_KEY else None
        self.analyzer = CryptoAnalyzer(
            Config.DATA_DIR,
            enable_ml=Config.ENABLE_ML_PREDICTIONS,
            enable_volume=Config.ENABLE_VOLUME_ANALYSIS,
            strategy_config={
                'ema_fast_period': Config.EMA_FAST_PERIOD,
                'ema_slow_period': Config.EMA_SLOW_PERIOD,
                'rsi_period': Config.RSI_PERIOD,
                'rsi_min': Config.RSI_MIN,
                'rsi_max': Config.RSI_MAX,
                'volume_lookback': Config.VOLUME_LOOKBACK,
                'require_volume_above_avg': Config.REQUIRE_VOLUME_ABOVE_AVG,
                'require_bullish_trend': Config.REQUIRE_BULLISH_TREND,
            }
        )
        self.notifier = NotificationManager(Config)
        self.portfolio = PortfolioTracker(
            Config.DATA_DIR,
            Config.TAKE_PROFIT_PERCENT,
            -abs(Config.STOP_LOSS_PERCENT),
            max_hold_minutes=Config.MAX_HOLD_MINUTES,
            trailing_stop_enabled=Config.TRAILING_STOP_ENABLED,
            trailing_stop_drop_percent=Config.TRAILING_STOP_DROP_PERCENT,
        )

        # CDP wallet client (Coinbase Advanced Trade / CDP keys) for holdings discovery
        try:
            self.wallet_client = CDPWalletClient(Config.COINBASE_API_KEY, Config.COINBASE_API_SECRET)
        except Exception as e:
            logger.debug(f"CDP wallet client unavailable (holdings scan disabled): {e}")
            self.wallet_client = None

        # Coinbase authenticated client (read-only usage here: discover wallet-held assets)
        try:
            self.trade_executor = TradeExecutor(
                Config.COINBASE_API_KEY,
                Config.COINBASE_API_SECRET,
                Config,
                Config.DATA_DIR,
            )
        except Exception as e:
            logger.debug(f"TradeExecutor unavailable (wallet holdings scan disabled): {e}")
            self.trade_executor = None

        # Cache CoinGecko /coins/markets snapshots to reduce 429 rate limits
        self._market_snapshots_cache = {}
        self._market_snapshots_cache_ts = 0.0
        
        self._stop_event = threading.Event()
        self._ui_callback = ui_callback
        self.running = False

    def _emit_ui(self, *, analysis=None, portfolio=None, trade=None, stats=None):
        cb = self._ui_callback
        if not callable(cb):
            return
        try:
            cb(analysis=analysis, portfolio=portfolio, trade=trade, stats=stats)
        except Exception:
            # UI should never crash the bot
            pass
    
    def start(self):
        """Start the bot."""
        logger.info("=" * 60)
        logger.info(f"{Fore.GREEN}Crypto Trading Bot Starting{Style.RESET_ALL}")
        logger.info("=" * 60)
        
        self.notifier.notify_bot_started()
        self._stop_event.clear()
        self.running = True
        
        try:
            self._main_loop()
        except KeyboardInterrupt:
            logger.info("\nBot stopped by user")
        except Exception as e:
            logger.exception(f"Fatal error: {e}")
            self.notifier.notify_error(str(e))
        finally:
            self.stop()
    
    def stop(self):
        """Stop the bot."""
        logger.info("Stopping bot...")
        self.running = False
        self._stop_event.set()
        self.notifier.notify_bot_stopped()
        logger.info("Bot stopped")
    
    def _main_loop(self):
        """Main bot loop."""
        iteration = 0
        
        while self.running:
            iteration += 1
            logger.info(f"\n{Fore.CYAN}{'=' * 60}")
            logger.info(f"Scan #{iteration} - {time.strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"{'=' * 60}{Style.RESET_ALL}")
            
            try:
                # Collect coins from enabled categories
                all_coins = set()
                wallet_symbols_raw = []
                wallet_balances = {}
                
                if self.config.ANALYZE_TOP_MARKET_CAP:
                    top_coins = self.coinbase.get_top_cryptocurrencies(
                        self.config.TOP_COINS_TO_ANALYZE
                    )
                    all_coins.update(top_coins)
                    logger.info(f"Added {len(top_coins)} top market cap coins (Coinbase)")
                
                if self.config.ANALYZE_TRENDING:
                    # CoinGecko trending
                    trending = self.coingecko.get_trending_coins()
                    all_coins.update(trending)
                    logger.info(f"Added {len(trending)} trending coins (CoinGecko)")
                    
                    # CoinMarketCap trending (if available)
                    if self.coinmarketcap:
                        try:
                            cmc_trending = self.coinmarketcap.get_trending(10)
                            cmc_symbols = [c.get('symbol') for c in cmc_trending if 'symbol' in c]
                            all_coins.update(cmc_symbols)
                            logger.info(f"Added {len(cmc_symbols)} trending coins (CoinMarketCap)")
                        except Exception as e:
                            logger.debug(f"CoinMarketCap trending not available: {e}")
                
                if self.config.ANALYZE_NEW_LAUNCHES:
                    # CoinGecko new coins
                    new_coins = self.coingecko.get_new_coins()
                    all_coins.update(new_coins)
                    logger.info(f"Added {len(new_coins)} new launch coins (CoinGecko)")
                    
                    # CoinMarketCap new listings (if available)
                    if self.coinmarketcap:
                        try:
                            cmc_new = self.coinmarketcap.get_new_listings(10)
                            cmc_new_symbols = [c.get('symbol') for c in cmc_new if 'symbol' in c]
                            all_coins.update(cmc_new_symbols)
                            logger.info(f"Added {len(cmc_new_symbols)} new listings (CoinMarketCap)")
                        except Exception as e:
                            logger.debug(f"CoinMarketCap new listings not available: {e}")
                
                if self.config.ANALYZE_TOP_GAINERS:
                    # CoinGecko gainers
                    gainers_data = self.coingecko.get_top_gainers()
                    gainers = [g['symbol'] for g in gainers_data]
                    all_coins.update(gainers)
                    logger.info(f"Added {len(gainers)} top gainers (CoinGecko)")
                    
                    # CoinMarketCap gainers (if available)
                    if self.coinmarketcap:
                        try:
                            cmc_gainers = self.coinmarketcap.get_top_gainers(10)
                            cmc_gainer_symbols = [g.get('symbol') for g in cmc_gainers if 'symbol' in g]
                            all_coins.update(cmc_gainer_symbols)
                            logger.info(f"Added {len(cmc_gainer_symbols)} top gainers (CoinMarketCap)")
                        except Exception as e:
                            logger.debug(f"CoinMarketCap gainers not available: {e}")
                    
                    # WorldCoinIndex gainers (if available)
                    if self.worldcoinindex:
                        try:
                            wci_gainers = self.worldcoinindex.get_gainers(10)
                            wci_gainer_symbols = [g.get('symbol') for g in wci_gainers if 'symbol' in g]
                            all_coins.update(wci_gainer_symbols)
                            logger.info(f"Added {len(wci_gainer_symbols)} top gainers (WorldCoinIndex)")
                        except Exception as e:
                            logger.debug(f"WorldCoinIndex gainers not available: {e}")
                
                # Include wallet-held assets so we always analyze what you own.
                if self.config.ANALYZE_WALLET_HOLDINGS and self.wallet_client:
                    try:
                        wallet_balances = self.wallet_client.get_held_symbols(exclude=("USD",))
                        wallet_symbols_raw = list(wallet_balances.keys())
                        if wallet_symbols_raw:
                            logger.info(f"Added {len(wallet_symbols_raw)} wallet-held coins (Coinbase CDP)")
                    except Exception as e:
                        logger.debug(f"Wallet holdings unavailable (CDP): {e}")

                if self.config.WALLET_SYMBOLS_ONLY and wallet_symbols_raw:
                    all_coins = set(wallet_symbols_raw)
                else:
                    all_coins.update(wallet_symbols_raw)

                # Preserve order: wallet symbols first (optional), then the rest
                if self.config.WALLET_PRIORITIZE and wallet_symbols_raw:
                    coins_to_analyze = list(dict.fromkeys(wallet_symbols_raw + list(all_coins)))
                else:
                    coins_to_analyze = list(all_coins)
                logger.info(f"Analyzing {len(coins_to_analyze)} total cryptocurrencies from multiple sources...")
                
                # Fetch current prices
                current_prices = self.coinbase.batch_get_prices(coins_to_analyze)
                logger.info(f"Fetched prices for {len(current_prices)} coins")

                # Apply wallet USD-value threshold now that we have prices
                wallet_symbols = []
                if wallet_balances:
                    try:
                        min_usd = float(self.config.WALLET_MIN_USD_VALUE)
                        for sym, qty in wallet_balances.items():
                            if sym in current_prices and (float(qty) * float(current_prices[sym])) >= min_usd:
                                wallet_symbols.append(sym)
                        if wallet_symbols_raw and not wallet_symbols:
                            logger.info(
                                f"Wallet holdings fetched, but none met WALLET_MIN_USD_VALUE (${min_usd:.2f})"
                            )
                    except Exception:
                        wallet_symbols = list(wallet_balances.keys())

                # Fetch 24h volume snapshots (used for volume-above-average strategy filter)
                market_snapshots = {}
                try:
                    ttl = int(self.config.COINGECKO_MARKET_SNAPSHOT_CACHE_SECONDS)
                    now_ts = time.time()
                    if ttl <= 0 or (now_ts - self._market_snapshots_cache_ts) >= ttl or not self._market_snapshots_cache:
                        self._market_snapshots_cache = self.coingecko.get_market_data_by_symbols(list(current_prices.keys()))
                        self._market_snapshots_cache_ts = now_ts
                    market_snapshots = self._market_snapshots_cache or {}
                except Exception as e:
                    market_snapshots = self._market_snapshots_cache or {}
                    # Even on failure, respect TTL before retrying.
                    self._market_snapshots_cache_ts = time.time()
                    logger.debug(f"CoinGecko market snapshot unavailable (using cache if present): {e}")
                
                # Analyze each cryptocurrency
                analyses = []
                for symbol in coins_to_analyze:
                    if symbol in current_prices:
                        snap = market_snapshots.get(symbol, {})
                        volume_24h = float(snap.get('total_volume', 0) or 0)
                        analysis = self.analyzer.analyze_crypto(
                            symbol,
                            current_prices[symbol],
                            volume=volume_24h,
                            market_data=snap
                        )
                        analyses.append(analysis)
                
                # Get top opportunities
                top_opportunities = self.analyzer.get_top_opportunities(analyses, limit=5)

                # Emit UI update
                stats = {
                    'scan_count': iteration,
                    'trade_count': len(self.portfolio.portfolio) if hasattr(self, 'portfolio') else 0,
                }
                try:
                    if self.portfolio.portfolio:
                        summary = self.portfolio.get_portfolio_summary(current_prices)
                        stats['profit_loss'] = float(summary.get('total_profit_loss', 0) or 0)
                        stats['portfolio_value'] = float(summary.get('total_current_value', 0) or 0)
                except Exception:
                    pass

                self._emit_ui(analysis=top_opportunities, stats=stats)
                
                # Display results
                self._display_top_opportunities(top_opportunities)
                
                # Check for buy signals
                self._check_buy_signals(top_opportunities)
                
                # Check portfolio for sell signals
                sell_signals = self.portfolio.check_sell_signals(current_prices)
                if sell_signals:
                    self._process_sell_signals(sell_signals)
                
                # Display portfolio summary
                if self.portfolio.portfolio:
                    self._display_portfolio_summary(current_prices)
                    try:
                        # Expose open positions to UI
                        self._emit_ui(portfolio=self.portfolio.portfolio)
                    except Exception:
                        pass
                
                # Display REAL Coinbase wallet holdings
                if self.wallet_client and wallet_balances:
                    self._display_real_wallet(wallet_balances, current_prices)
                
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
            
            # Wait before next iteration
            logger.info(f"\nWaiting {self.config.CHECK_INTERVAL} seconds until next scan...")
            self._stop_event.wait(timeout=float(self.config.CHECK_INTERVAL))
    
    def _display_top_opportunities(self, opportunities: list):
        """Display top trading opportunities.
        
        Args:
            opportunities: List of analysis results
        """
        logger.info(f"\n{Fore.YELLOW}📊 TOP OPPORTUNITIES:{Style.RESET_ALL}")
        logger.info("─" * 80)
        
        for i, opp in enumerate(opportunities, 1):
            color = Fore.GREEN if opp['profit_score'] >= 70 else Fore.YELLOW if opp['profit_score'] >= 50 else Fore.WHITE
            
            logger.info(
                f"{color}{i}. {opp['symbol']:<6} "
                f"${opp['current_price']:>10,.2f} | "
                f"Score: {opp['profit_score']:>5.1f} | "
                f"24h: {opp['price_change_24h']:>+6.2f}% | "
                f"Momentum: {opp['momentum']:>+6.2f} | "
                f"{opp['recommendation']}{Style.RESET_ALL}"
            )
    
    def _check_buy_signals(self, opportunities: list):
        """Check for buy signals and send notifications.
        
        Args:
            opportunities: List of analysis results
        """
        for opp in opportunities:
            strategy_buy = bool(opp.get('strategy_buy'))

            if self.config.USE_STRATEGY_SIGNALS_ONLY:
                should_buy = strategy_buy
            else:
                should_buy = (opp.get('recommendation') in ['STRONG_BUY', 'BUY'] and opp.get('profit_score', 0) >= 60)

            if not should_buy:
                continue

            # Risk/position sizing (paper sizing; Coinbase spot does not support leverage)
            tp_pct = float(self.config.TAKE_PROFIT_PERCENT)
            sl_pct = float(self.config.STOP_LOSS_PERCENT)
            risk_usd = (float(self.config.ACCOUNT_SIZE_USD) * float(self.config.RISK_PER_TRADE_PERCENT) / 100.0)
            position_size_usd = (risk_usd / (sl_pct / 100.0)) if sl_pct > 0 else 0.0

            logger.info(f"{Fore.GREEN}🚀 BUY SIGNAL: {opp['symbol']}{Style.RESET_ALL}")
            self.notifier.notify_buy_opportunity(
                opp['symbol'],
                opp['current_price'],
                opp.get('profit_score', 0),
                opp.get('recommendation', 'BUY'),
                tp_percent=tp_pct,
                sl_percent=sl_pct,
                rsi=opp.get('rsi'),
                ema_fast=opp.get('ema_fast'),
                ema_slow=opp.get('ema_slow'),
                volume_above_avg=opp.get('volume_above_avg'),
                bullish_trend=opp.get('bullish_trend'),
                max_hold_minutes=int(self.config.MAX_HOLD_MINUTES),
                risk_usd=risk_usd,
                position_size_usd=position_size_usd,
                leverage=float(self.config.LEVERAGE),
            )

            # Paper position tracking so TP/SL/time exits can trigger in PortfolioTracker
            if self.config.PAPER_TRADING_ENABLED and self.portfolio.can_open_new_position(
                opp['symbol'],
                cooldown_minutes=int(self.config.REENTRY_COOLDOWN_MINUTES),
            ):
                amount_crypto = (position_size_usd / opp['current_price']) if opp['current_price'] > 0 else 0
                notes = "PAPER: EMA/RSI/Volume/Trend strategy"
                self.portfolio.add_position(opp['symbol'], opp['current_price'], amount_crypto, notes=notes)
                self._emit_ui(trade={
                    'type': 'BUY',
                    'symbol': opp['symbol'],
                    'amount_usd': float(position_size_usd or 0),
                    'timestamp': datetime.now(timezone.utc).isoformat(),
                })
    
    def _process_sell_signals(self, sell_signals: list):
        """Process and notify sell signals.
        
        Args:
            sell_signals: List of sell signal dictionaries
        """
        logger.info(f"\n{Fore.RED}⚠️  SELL SIGNALS DETECTED:{Style.RESET_ALL}")
        logger.info("─" * 80)
        
        for signal in sell_signals:
            color = Fore.GREEN if signal['profit_percent'] > 0 else Fore.RED
            
            logger.info(
                f"{color}{signal['symbol']:<6} | "
                f"Entry: ${signal['entry_price']:>10,.2f} | "
                f"Current: ${signal['current_price']:>10,.2f} | "
                f"P/L: {signal['profit_percent']:>+6.2f}% | "
                f"{signal['reason']}{Style.RESET_ALL}"
            )
            
            # Send notification (if enabled)
            if self.config.ENABLE_SELL_SIGNAL_NOTIFICATIONS:
                self.notifier.notify_sell_signal(
                    signal['symbol'],
                    signal['entry_price'],
                    signal['current_price'],
                    signal['profit_percent'],
                    signal['reason']
                )

            # Paper mode: close position so new entries are possible
            if self.config.PAPER_TRADING_ENABLED:
                try:
                    self.portfolio.remove_position(signal['position_id'])
                    self.portfolio.record_exit(signal['symbol'])
                    self._emit_ui(trade={
                        'type': 'SELL',
                        'symbol': signal['symbol'],
                        'amount_usd': 0.0,
                        'timestamp': datetime.now(timezone.utc).isoformat(),
                    })
                except Exception as e:
                    logger.debug(f"Failed to close paper position: {e}")
    
    def _display_portfolio_summary(self, current_prices: dict):
        """Display portfolio summary.
        
        Args:
            current_prices: Dictionary of current prices
        """
        summary = self.portfolio.get_portfolio_summary(current_prices)
        
        logger.info(f"\n{Fore.CYAN}💼 PORTFOLIO SUMMARY (Paper):{Style.RESET_ALL}")
        logger.info("─" * 80)
        logger.info(f"Positions: {summary['num_positions']}")
        logger.info(f"Total Invested: ${summary['total_invested']:,.2f}")
        logger.info(f"Current Value: ${summary['total_current_value']:,.2f}")
        
        color = Fore.GREEN if summary['total_profit_loss'] >= 0 else Fore.RED
        logger.info(
            f"{color}Total P/L: ${summary['total_profit_loss']:+,.2f} "
            f"({summary['total_profit_percent']:+.2f}%){Style.RESET_ALL}"
        )
    
    def _display_real_wallet(self, wallet_balances: dict, current_prices: dict):
        """Display REAL Coinbase wallet holdings with live prices.
        
        Args:
            wallet_balances: Dictionary of symbol -> amount from Coinbase
            current_prices: Dictionary of current prices
        """
        logger.info(f"\n{Fore.MAGENTA}💰 REAL COINBASE WALLET:{Style.RESET_ALL}")
        logger.info("─" * 80)
        
        total_value = 0.0
        holdings = []
        
        for symbol, amount in wallet_balances.items():
            amount = float(amount)
            if amount <= 0:
                continue
            price = current_prices.get(symbol, 0)
            value = amount * price
            if value >= 0.01:  # Only show holdings worth at least 1 cent
                holdings.append((symbol, amount, price, value))
                total_value += value
        
        # Sort by value descending
        holdings.sort(key=lambda x: x[3], reverse=True)
        
        for symbol, amount, price, value in holdings:
            if price > 0:
                logger.info(
                    f"{Fore.WHITE}{symbol:<6} {amount:>14.6f} @ ${price:>10,.2f} = "
                    f"{Fore.GREEN}${value:>10,.2f}{Style.RESET_ALL}"
                )
            else:
                logger.info(
                    f"{Fore.WHITE}{symbol:<6} {amount:>14.6f} @ "
                    f"{Fore.YELLOW}(no price){Style.RESET_ALL}"
                )
        
        logger.info("─" * 80)
        logger.info(f"{Fore.GREEN}📊 TOTAL WALLET VALUE: ${total_value:,.2f}{Style.RESET_ALL}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Crypto Trading Bot (terminal)")
    parser.add_argument(
        "--discord-only",
        action="store_true",
        help="Disable desktop/email/sms/sound alerts and send alerts to Discord webhook only (requires DISCORD_WEBHOOK_URL).",
    )
    parser.add_argument(
        "--no-desktop",
        action="store_true",
        help="Disable Windows desktop notifications.",
    )
    args = parser.parse_args()

    print(f"""
{Fore.CYAN}╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║         🤖 CRYPTO TRADING BOT WITH AI ANALYSIS 🤖         ║
║                                                           ║
║  Monitors cryptocurrency markets and provides intelligent ║
║  buy/sell signals with multi-channel notifications       ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝{Style.RESET_ALL}
    """)

    if args.discord_only:
        if not str(getattr(Config, "DISCORD_WEBHOOK_URL", "")).strip():
            logger.error("--discord-only requires DISCORD_WEBHOOK_URL to be set in .env")
            sys.exit(2)

        Config.ENABLE_DISCORD_NOTIFICATIONS = True
        Config.ENABLE_DESKTOP_NOTIFICATIONS = False
        Config.ENABLE_EMAIL_ALERTS = False
        Config.ENABLE_SMS_ALERTS = False
        Config.ENABLE_SOUND_ALERTS = False
        logger.info("Discord-only notifications enabled (desktop/email/sms/sound disabled)")
    elif args.no_desktop:
        Config.ENABLE_DESKTOP_NOTIFICATIONS = False
        logger.info("Desktop notifications disabled")
    
    try:
        bot = CryptoTradingBot()
        bot.start()
    except Exception as e:
        logger.exception(f"Failed to start bot: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
