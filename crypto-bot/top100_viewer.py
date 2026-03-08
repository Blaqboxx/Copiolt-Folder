"""Standalone GUI app to view top 100 cryptocurrency analysis results."""
import tkinter as tk
from tkinter import ttk, scrolledtext
import json
from pathlib import Path
import sys
from datetime import datetime
import threading
import time

from src.config import Config
from src.coinbase_client import CoinbaseClient
from src.coingecko_client import CoinGeckoClient
from src.coinmarketcap_client import CoinMarketCapClient
from src.worldcoinindex_client import WorldCoinIndexClient
from src.ai_analyzer import CryptoAnalyzer


class Top100ViewerApp:
    """GUI application to view top 100 crypto analysis."""
    
    def __init__(self, root):
        """Initialize the application."""
        self.root = root
        self.root.title("Crypto Trading Bot - Top 100 Analyzer")
        self.root.geometry("1400x800")
        
        # Initialize components
        self.coinbase = CoinbaseClient(Config.COINBASE_API_KEY, Config.COINBASE_API_SECRET)
        self.coingecko = CoinGeckoClient()
        self.coinmarketcap = CoinMarketCapClient(Config.COINMARKETCAP_API_KEY) if Config.COINMARKETCAP_API_KEY else None
        self.worldcoinindex = WorldCoinIndexClient(Config.WORLDCOININDEX_API_KEY) if Config.WORLDCOININDEX_API_KEY else None
        self.analyzer = CryptoAnalyzer(
            Config.DATA_DIR,
            enable_ml=False,  # Disable ML for faster analysis
            enable_volume=True
        )
        
        self.analyses = []
        self.is_scanning = False
        self.auto_refresh = tk.BooleanVar(value=False)
        
        self.setup_ui()
        
    def setup_ui(self):
        """Set up the user interface."""
        # Title
        title_frame = tk.Frame(self.root, bg="#1e3a5f", pady=10)
        title_frame.pack(fill=tk.X)
        
        title_label = tk.Label(
            title_frame,
            text="🤖 Crypto Trading Bot - Top 100 Analysis 🤖",
            font=("Arial", 18, "bold"),
            bg="#1e3a5f",
            fg="white"
        )
        title_label.pack()
        
        # Control panel
        control_frame = tk.Frame(self.root, pady=10)
        control_frame.pack(fill=tk.X)
        
        self.scan_button = tk.Button(
            control_frame,
            text="🔍 Scan Top 100",
            command=self.start_scan,
            font=("Arial", 12, "bold"),
            bg="#4CAF50",
            fg="white",
            padx=20,
            pady=5
        )
        self.scan_button.pack(side=tk.LEFT, padx=10)
        
        self.status_label = tk.Label(
            control_frame,
            text="Ready to scan",
            font=("Arial", 10),
            fg="gray"
        )
        self.status_label.pack(side=tk.LEFT, padx=10)
        
        auto_refresh_check = tk.Checkbutton(
            control_frame,
            text="Auto-refresh every 5 minutes",
            variable=self.auto_refresh,
            command=self.toggle_auto_refresh,
            font=("Arial", 10)
        )
        auto_refresh_check.pack(side=tk.LEFT, padx=10)
        
        # Filter controls
        filter_frame = tk.Frame(self.root, pady=5)
        filter_frame.pack(fill=tk.X)
        
        tk.Label(filter_frame, text="Filter:", font=("Arial", 10)).pack(side=tk.LEFT, padx=10)
        
        self.filter_var = tk.StringVar(value="all")
        filters = [
            ("All", "all"),
            ("STRONG BUY", "STRONG_BUY"),
            ("BUY", "BUY"),
            ("Top 20", "top20")
        ]
        
        for text, value in filters:
            tk.Radiobutton(
                filter_frame,
                text=text,
                variable=self.filter_var,
                value=value,
                command=self.apply_filter,
                font=("Arial", 9)
            ).pack(side=tk.LEFT, padx=5)
        
        # Results table
        table_frame = tk.Frame(self.root)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Scrollbars
        vsb = tk.Scrollbar(table_frame, orient=tk.VERTICAL)
        hsb = tk.Scrollbar(table_frame, orient=tk.HORIZONTAL)
        
        # Treeview
        columns = (
            "rank", "symbol", "price", "score", "recommendation",
            "change_1h", "change_24h", "momentum", "volatility"
        )
        
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            yscrollcommand=vsb.set,
            xscrollcommand=hsb.set,
            height=30
        )
        
        vsb.config(command=self.tree.yview)
        hsb.config(command=self.tree.xview)
        
        # Column headings
        headings = {
            "rank": "#",
            "symbol": "Symbol",
            "price": "Price (USD)",
            "score": "Score",
            "recommendation": "Signal",
            "change_1h": "1h %",
            "change_24h": "24h %",
            "momentum": "Momentum",
            "volatility": "Volatility"
        }
        
        widths = {
            "rank": 40,
            "symbol": 80,
            "price": 120,
            "score": 80,
            "recommendation": 120,
            "change_1h": 80,
            "change_24h": 80,
            "momentum": 100,
            "volatility": 100
        }
        
        for col in columns:
            self.tree.heading(col, text=headings[col], command=lambda c=col: self.sort_by(c))
            self.tree.column(col, width=widths[col], anchor=tk.CENTER)
        
        # Grid layout
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        
        # Configure row colors
        self.tree.tag_configure('strong_buy', background='#c8e6c9')
        self.tree.tag_configure('buy', background='#e8f5e9')
        self.tree.tag_configure('hold', background='#fff9c4')
        self.tree.tag_configure('sell', background='#ffccbc')
        self.tree.tag_configure('strong_sell', background='#ffcdd2')
        
        # Footer
        footer_frame = tk.Frame(self.root, bg="#f0f0f0", pady=5)
        footer_frame.pack(fill=tk.X)
        
        self.footer_label = tk.Label(
            footer_frame,
            text="Ready • No data yet",
            font=("Arial", 9),
            bg="#f0f0f0"
        )
        self.footer_label.pack()
        
    def start_scan(self):
        """Start scanning cryptocurrencies."""
        if self.is_scanning:
            return
        
        self.is_scanning = True
        self.scan_button.config(state=tk.DISABLED, text="⏳ Scanning...")
        self.status_label.config(text="Fetching data...", fg="blue")
        
        # Run scan in background thread
        thread = threading.Thread(target=self.scan_cryptos, daemon=True)
        thread.start()
        
    def scan_cryptos(self):
        """Scan and analyze cryptocurrencies."""
        try:
            self.update_status("Collecting coins from all categories...")
            
            # Collect coins from all sources
            all_coins = set()
            
            # Top market cap
            top_coins = self.coinbase.get_top_cryptocurrencies(100)
            all_coins.update(top_coins)
            
            # CoinGecko
            trending = self.coingecko.get_trending_coins()
            all_coins.update(trending)
            
            gainers_data = self.coingecko.get_top_gainers(20)
            gainers = [g['symbol'] for g in gainers_data]
            all_coins.update(gainers)
            
            # CoinMarketCap (if available)
            if self.coinmarketcap:
                try:
                    cmc_listings = self.coinmarketcap.get_symbols_list(50)
                    all_coins.update(cmc_listings)
                    
                    cmc_gainers = self.coinmarketcap.get_top_gainers(20)
                    cmc_gainer_symbols = [g.get('symbol') for g in cmc_gainers if 'symbol' in g]
                    all_coins.update(cmc_gainer_symbols)
                except Exception as e:
                    print(f"CoinMarketCap error: {e}")
            
            # WorldCoinIndex (if available)
            if self.worldcoinindex:
                try:
                    wci_gainers = self.worldcoinindex.get_gainers(20)
                    wci_symbols = [g.get('symbol') for g in wci_gainers if 'symbol' in g]
                    all_coins.update(wci_symbols)
                except Exception as e:
                    print(f"WorldCoinIndex error: {e}")
            
            coins_list = list(all_coins)[:100]  # Limit to top 100
            
            self.update_status(f"Fetching prices for {len(coins_list)} coins...")
            
            # Fetch prices
            current_prices = self.coinbase.batch_get_prices(coins_list)
            
            self.update_status(f"Analyzing {len(current_prices)} coins...")
            
            # Analyze each coin
            analyses = []
            for i, symbol in enumerate(coins_list, 1):
                if symbol in current_prices:
                    try:
                        analysis = self.analyzer.analyze_crypto(symbol, current_prices[symbol])
                        analyses.append(analysis)
                        
                        if i % 10 == 0:
                            self.update_status(f"Analyzed {i}/{len(current_prices)} coins...")
                    except Exception as e:
                        print(f"Error analyzing {symbol}: {e}")
            
            # Sort by profit score
            analyses.sort(key=lambda x: x['profit_score'], reverse=True)
            
            self.analyses = analyses
            self.update_table()
            
            self.update_status("Scan complete!", "green")
            self.root.after(2000, lambda: self.update_status("Ready", "gray"))
            
        except Exception as e:
            self.update_status(f"Error: {str(e)}", "red")
        finally:
            self.is_scanning = False
            self.root.after(0, lambda: self.scan_button.config(state=tk.NORMAL, text="🔍 Scan Top 100"))
    
    def update_table(self):
        """Update the results table."""
        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        # Apply filter
        filtered = self.get_filtered_analyses()
        
        # Add new items
        for i, analysis in enumerate(filtered, 1):
            values = (
                i,
                analysis['symbol'],
                f"${analysis['current_price']:,.2f}",
                f"{analysis['profit_score']:.1f}",
                analysis['recommendation'],
                f"{analysis['price_change_1h']:+.2f}%",
                f"{analysis['price_change_24h']:+.2f}%",
                f"{analysis['momentum']:+.2f}",
                f"{analysis['volatility']:.2f}"
            )
            
            # Determine row color based on recommendation
            tag = analysis['recommendation'].lower().replace(' ', '_')
            self.tree.insert("", tk.END, values=values, tags=(tag,))
        
        # Update footer
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.footer_label.config(
            text=f"Last updated: {timestamp} • Showing {len(filtered)} of {len(self.analyses)} coins"
        )
    
    def get_filtered_analyses(self):
        """Get filtered list of analyses based on current filter."""
        filter_value = self.filter_var.get()
        
        if filter_value == "all":
            return self.analyses
        elif filter_value == "top20":
            return self.analyses[:20]
        else:
            return [a for a in self.analyses if a['recommendation'] == filter_value]
    
    def apply_filter(self):
        """Apply the selected filter."""
        if self.analyses:
            self.update_table()
    
    def sort_by(self, column):
        """Sort table by column."""
        # This is a simplified sort - you could enhance it
        pass
    
    def update_status(self, message, color="blue"):
        """Update status label."""
        self.root.after(0, lambda: self.status_label.config(text=message, fg=color))
    
    def toggle_auto_refresh(self):
        """Toggle auto-refresh."""
        if self.auto_refresh.get():
            self.schedule_auto_refresh()
    
    def schedule_auto_refresh(self):
        """Schedule automatic refresh."""
        if self.auto_refresh.get():
            self.start_scan()
            self.root.after(300000, self.schedule_auto_refresh)  # 5 minutes


def main():
    """Main entry point."""
    root = tk.Tk()
    app = Top100ViewerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
