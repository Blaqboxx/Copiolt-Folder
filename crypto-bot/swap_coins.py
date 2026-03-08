"""Swap/Exchange Tool - Liquidate coins and buy others.

Usage:
    python swap_coins.py DOGE BTC           # Swap all DOGE for BTC
    python swap_coins.py DOGE BTC 50        # Swap 50 DOGE for BTC
    python swap_coins.py DOGE BTC --pct 50  # Swap 50% of DOGE for BTC
    python swap_coins.py DOGE USD           # Liquidate DOGE to USD
    python swap_coins.py --list             # List your holdings
"""
import sys
import argparse
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.config import Config
from src.trade_executor import TradeExecutor
from src.cdp_wallet_client import CDPWalletClient
from src.coinbase_client import CoinbaseClient
from colorama import init, Fore, Style

init(autoreset=True)


def list_holdings():
    """List current holdings with values."""
    print(f"\n{Fore.CYAN}📊 YOUR COINBASE HOLDINGS:{Style.RESET_ALL}")
    print("=" * 60)
    
    wallet = CDPWalletClient(Config.COINBASE_API_KEY, Config.COINBASE_API_SECRET)
    coinbase = CoinbaseClient()
    
    holdings = wallet.get_held_symbols(exclude=("USD",))
    
    if not holdings:
        print(f"{Fore.YELLOW}No crypto holdings found.{Style.RESET_ALL}")
        return
    
    # Get prices
    prices = coinbase.batch_get_prices(list(holdings.keys()))
    
    total_value = 0.0
    rows = []
    
    for symbol, amount in holdings.items():
        amount = float(amount)
        price = prices.get(symbol, 0)
        value = amount * price
        if value >= 0.01:
            rows.append((symbol, amount, price, value))
            total_value += value
    
    rows.sort(key=lambda x: x[3], reverse=True)
    
    for symbol, amount, price, value in rows:
        print(f"  {Fore.WHITE}{symbol:<8}{Style.RESET_ALL} "
              f"{amount:>14.6f} @ ${price:>10,.2f} = "
              f"{Fore.GREEN}${value:>10,.2f}{Style.RESET_ALL}")
    
    print("=" * 60)
    print(f"{Fore.GREEN}TOTAL VALUE: ${total_value:,.2f}{Style.RESET_ALL}\n")
    return holdings


def confirm_swap(from_sym, to_sym, amount, value_usd):
    """Ask user to confirm the swap."""
    print(f"\n{Fore.YELLOW}⚠️  CONFIRM SWAP:{Style.RESET_ALL}")
    print(f"   Sell: {Fore.RED}{amount:.6f} {from_sym}{Style.RESET_ALL}")
    print(f"   Buy:  {Fore.GREEN}{to_sym}{Style.RESET_ALL}")
    print(f"   Est. Value: ${value_usd:.2f}")
    
    response = input(f"\n{Fore.YELLOW}Proceed? (yes/no): {Style.RESET_ALL}").strip().lower()
    return response in ('yes', 'y')


def main():
    parser = argparse.ArgumentParser(description="Swap/Exchange Crypto Coins")
    parser.add_argument('from_coin', nargs='?', help='Coin to sell (e.g., DOGE)')
    parser.add_argument('to_coin', nargs='?', help='Coin to buy (e.g., BTC) or USD to liquidate')
    parser.add_argument('amount', nargs='?', type=float, help='Amount to swap (optional)')
    parser.add_argument('--pct', type=float, help='Percentage of holdings to swap (0-100)')
    parser.add_argument('--list', '-l', action='store_true', help='List holdings')
    parser.add_argument('--yes', '-y', action='store_true', help='Skip confirmation')
    
    args = parser.parse_args()
    
    # List mode
    if args.list or not args.from_coin:
        list_holdings()
        if not args.from_coin:
            print("Usage: python swap_coins.py FROM_COIN TO_COIN [AMOUNT]")
            print("       python swap_coins.py --list")
        return
    
    if not args.to_coin:
        print(f"{Fore.RED}Error: Must specify target coin (or USD to liquidate){Style.RESET_ALL}")
        return
    
    from_sym = args.from_coin.upper()
    to_sym = args.to_coin.upper()
    
    # Check trading is enabled
    if not Config.AUTO_TRADING_ENABLED:
        print(f"{Fore.RED}ERROR: AUTO_TRADING_ENABLED=False in .env{Style.RESET_ALL}")
        print("Set AUTO_TRADING_ENABLED=True to enable real trading.")
        return
    
    if Config.RECOMMENDATION_ONLY:
        print(f"{Fore.RED}ERROR: RECOMMENDATION_ONLY=True in .env{Style.RESET_ALL}")
        print("Set RECOMMENDATION_ONLY=False to enable real trading.")
        return
    
    # Initialize executor
    executor = TradeExecutor(
        Config.COINBASE_API_KEY,
        Config.COINBASE_API_SECRET,
        Config,
        Config.DATA_DIR
    )
    
    # Get current balance
    wallet = CDPWalletClient(Config.COINBASE_API_KEY, Config.COINBASE_API_SECRET)
    coinbase = CoinbaseClient()
    
    holdings = wallet.get_held_symbols()
    if from_sym not in holdings or float(holdings[from_sym]) <= 0:
        print(f"{Fore.RED}ERROR: No {from_sym} in your wallet{Style.RESET_ALL}")
        list_holdings()
        return
    
    current_balance = float(holdings[from_sym])
    
    # Determine amount
    if args.pct is not None:
        swap_amount = current_balance * (min(100, max(0, args.pct)) / 100.0)
    elif args.amount is not None:
        swap_amount = min(args.amount, current_balance)
    else:
        swap_amount = current_balance
    
    # Get price estimate
    price = coinbase.get_spot_price(f"{from_sym}-USD") or 0
    value_usd = swap_amount * price
    
    print(f"\n{Fore.CYAN}📊 SWAP DETAILS:{Style.RESET_ALL}")
    print(f"   From: {from_sym} (balance: {current_balance:.6f})")
    print(f"   To:   {to_sym}")
    print(f"   Amount: {swap_amount:.6f} {from_sym}")
    print(f"   Est. Value: ${value_usd:.2f}")
    
    # Confirm
    if not args.yes and not confirm_swap(from_sym, to_sym, swap_amount, value_usd):
        print(f"{Fore.YELLOW}Swap cancelled.{Style.RESET_ALL}")
        return
    
    # Execute swap
    if to_sym == 'USD':
        # Liquidate to USD
        print(f"\n{Fore.CYAN}Liquidating {from_sym} to USD...{Style.RESET_ALL}")
        result = executor.liquidate_to_usd(from_sym, amount=swap_amount)
    else:
        # Swap to another coin
        print(f"\n{Fore.CYAN}Swapping {from_sym} → {to_sym}...{Style.RESET_ALL}")
        result = executor.swap_coins(from_sym, to_sym, amount=swap_amount)
    
    if result:
        print(f"\n{Fore.GREEN}✅ SUCCESS!{Style.RESET_ALL}")
        if to_sym == 'USD':
            print(f"   Sold {swap_amount:.6f} {from_sym}")
            print(f"   Received: ${result.get('amount_usd', 0):.2f} USD")
        else:
            print(f"   Swapped: {result.get('from_amount', 0):.6f} {from_sym}")
            print(f"   Received: {result.get('to_amount', 0):.6f} {to_sym}")
    else:
        print(f"\n{Fore.RED}❌ SWAP FAILED{Style.RESET_ALL}")
        print("Check logs for details.")


if __name__ == "__main__":
    main()
