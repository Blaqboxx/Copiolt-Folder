"""Quick script to check your Coinbase wallet holdings."""
from src.cdp_wallet_client import CDPWalletClient
from src.config import Config

print("=" * 50)
print("CHECKING YOUR COINBASE WALLET HOLDINGS")
print("=" * 50)

# Check API key format
api_key = Config.COINBASE_API_KEY
print(f"\nAPI Key format: {api_key[:40]}..." if len(api_key) > 40 else f"API Key: {api_key}")

try:
    client = CDPWalletClient(api_key, Config.COINBASE_API_SECRET)
    print("\nCDP Client initialized successfully")
    
    # Get holdings
    holdings = client.get_held_symbols(exclude=("USD",))
    
    if holdings:
        print(f"\nFound {len(holdings)} non-USD holdings:\n")
        for symbol, amount in holdings.items():
            print(f"  {symbol}: {amount:.8f}")
    else:
        print("\nNo non-USD holdings found in your wallet.")
        print("This could mean:")
        print("  1. Your API key doesn't have 'view' permissions")
        print("  2. Your Coinbase account has no crypto holdings")
        print("  3. Holdings are in a different account type")
        
except Exception as e:
    print(f"\nERROR connecting to Coinbase: {e}")
    print("\nTroubleshooting:")
    print("  1. Check that COINBASE_API_KEY is your CDP key ID")
    print("  2. Check that COINBASE_API_SECRET is the full PEM private key")
    print("  3. Ensure the API key has 'view' permissions enabled")
