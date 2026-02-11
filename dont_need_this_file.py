#!/usr/bin/env python3
"""
🚀 ROBINPUMP.FUN REAL-TIME TERMINAL DASHBOARD
The 4th Year Guy Killer 😎
"""

import requests
import json
import time
import asyncio
import aiohttp
from datetime import datetime, timedelta
from collections import deque
from typing import Dict, List, Optional
import os
import sys
from dataclasses import dataclass
import signal

# Rich for beautiful terminal UI
from rich.console import Console
from rich.table import Table
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.text import Text
from rich.columns import Columns
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.style import Style
from rich.align import Align

# ============================================================================
# CONFIGURATION
# ============================================================================

@dataclass
class Config:
    """Configuration for the dashboard"""
    API_URL = "https://api.goldsky.com/api/public/project_cmjjrebt3mxpt01rm9yi04vqq/subgraphs/pump-charts/v2/gn"
    UPDATE_INTERVAL = 2  # seconds
    MAX_COINS_DISPLAY = 20
    ALERT_VOLUME_SPIKE = 5.0  # 5x volume spike
    ALERT_PRICE_CHANGE = 20.0  # 20% price change
    REQUEST_TIMEOUT = 10
    MAX_RETRIES = 3

# ============================================================================
# DATA MODELS
# ============================================================================

@dataclass
class Coin:
    """Represents a meme coin"""
    id: str
    name: str
    symbol: str
    price_eth: float
    price_usd: float
    volume_eth: float
    volume_usd: float
    trades_24h: int
    created_at: int
    creator: str
    pool: Optional[str]
    is_graduated: bool
    
    # Real-time tracking
    last_update: float = 0
    price_change_5m: float = 0
    volume_change_5m: float = 0
    last_trade_time: float = 0
    
    def __post_init__(self):
        self.last_update = time.time()

@dataclass
class Trade:
    """Represents a single trade"""
    id: str
    coin_symbol: str
    coin_name: str
    price_usd: float
    amount_usd: float
    trade_type: str  # BUY or SELL
    timestamp: int
    
    @property
    def time_ago(self) -> str:
        """Human readable time ago"""
        secs = time.time() - self.timestamp
        if secs < 60:
            return f"{int(secs)}s ago"
        elif secs < 3600:
            return f"{int(secs/60)}m ago"
        else:
            return f"{int(secs/3600)}h ago"

# ============================================================================
# API CLIENT
# ============================================================================

class RobinPumpAPI:
    """Handles API communication with anti-ban measures"""
    
    def __init__(self):
        self.base_url = Config.API_URL
        self.session = requests.Session()
        self.setup_headers()
        self.request_count = 0
        self.last_request_time = 0
        self.min_request_interval = 0.8  # Slightly slower than their 1s
        
    def setup_headers(self):
        """Setup headers identical to robinpump.fun"""
        self.session.headers.update({
            "Content-Type": "application/json",
            "Origin": "https://robinpump.fun",
            "Referer": "https://robinpump.fun/",
            "User-Agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:147.0) Gecko/20100101 Firefox/147.0",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive"
        })
    
    def _respect_rate_limit(self):
        """Ensure we don't flood the API"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.min_request_interval:
            sleep_time = self.min_request_interval - time_since_last
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def query(self, query: str, variables: dict = None, retries: int = Config.MAX_RETRIES) -> Optional[dict]:
        """Execute GraphQL query"""
        self._respect_rate_limit()
        self.request_count += 1
        
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        
        for attempt in range(retries):
            try:
                response = self.session.post(
                    self.base_url, 
                    json=payload, 
                    timeout=Config.REQUEST_TIMEOUT
                )
                
                # Check for rate limiting
                if response.status_code == 429:
                    wait_time = 30 * (attempt + 1)
                    print(f"⚠️  Rate limited! Waiting {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                
                response.raise_for_status()
                data = response.json()
                
                # Check for GraphQL errors
                if "errors" in data:
                    print(f"❌ GraphQL Error: {data['errors']}")
                    return None
                
                return data["data"] if "data" in data else data
                
            except requests.exceptions.RequestException as e:
                print(f"❌ Request failed (attempt {attempt + 1}/{retries}): {e}")
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                continue
        
        return None
    
    def get_all_coins(self) -> List[Coin]:
        """Fetch all active coins"""
        query = """
        {
          curves(first: 200, orderBy: createdAt, orderDirection: desc, where: {graduated: false}) {
            id
            name
            symbol
            lastPriceEth
            lastPriceUsd
            totalVolumeEth
            totalVolumeUsd
            tradeCount
            createdAt
            creator
            pool
            graduated
            token {
              name
              symbol
            }
          }
        }
        """
        
        data = self.query(query)
        if not data:
            return []
        
        coins = []
        for curve in data.get("curves", []):
            try:
                coin = Coin(
                    id=curve["id"],
                    name=curve.get("name", "Unknown")[:20],
                    symbol=curve.get("symbol", "UNK")[:8],
                    price_eth=float(curve.get("lastPriceEth", 0)),
                    price_usd=float(curve.get("lastPriceUsd", 0)),
                    volume_eth=float(curve.get("totalVolumeEth", 0)),
                    volume_usd=float(curve.get("totalVolumeUsd", 0)),
                    trades_24h=int(curve.get("tradeCount", 0)),
                    created_at=int(curve.get("createdAt", 0)),
                    creator=curve.get("creator", "")[:10],
                    pool=curve.get("pool"),
                    is_graduated=curve.get("graduated", False)
                )
                coins.append(coin)
            except (ValueError, KeyError) as e:
                continue
        
        return coins
    
    def get_recent_trades(self, since_timestamp: int = None) -> List[Trade]:
        """Fetch recent trades"""
        if since_timestamp is None:
            since_timestamp = int(time.time()) - 300  # Last 5 minutes
        
        query = """
        query GetRecentTrades($timestamp: BigInt!) {
          trades(first: 50, orderBy: timestamp, orderDirection: desc, 
                 where: {timestamp_gte: $timestamp}) {
            id
            curve {
              symbol
              name
            }
            priceEth
            priceUsd
            ethAmount
            tokenAmount
            tradeType
            timestamp
          }
        }
        """
        
        variables = {"timestamp": str(since_timestamp)}
        data = self.query(query, variables)
        if not data:
            return []
        
        trades = []
        for trade in data.get("trades", []):
            try:
                trade_obj = Trade(
                    id=trade["id"],
                    coin_symbol=trade["curve"].get("symbol", "UNK"),
                    coin_name=trade["curve"].get("name", "Unknown"),
                    price_usd=float(trade.get("priceUsd", 0)),
                    amount_usd=float(trade.get("ethAmount", 0)) * 3200,  # Approx ETH price
                    trade_type=trade.get("tradeType", "UNKNOWN"),
                    timestamp=int(trade.get("timestamp", 0))
                )
                trades.append(trade_obj)
            except (ValueError, KeyError):
                continue
        
        return trades

# ============================================================================
# DASHBOARD ENGINE
# ============================================================================

class RobinPumpDashboard:
    """The main terminal dashboard"""
    
    def __init__(self):
        self.api = RobinPumpAPI()
        self.console = Console()
        self.coins: Dict[str, Coin] = {}
        self.recent_trades: deque = deque(maxlen=50)
        self.alerts: deque = deque(maxlen=20)
        self.last_update_time = 0
        self.start_time = time.time()
        self.total_updates = 0
        self.total_trades = 0
        
        # Price tracking for changes
        self.price_history: Dict[str, deque] = {}
        self.volume_history: Dict[str, deque] = {}
        
        # Stats
        self.stats = {
            "total_coins": 0,
            "total_volume_24h": 0,
            "active_trades_5m": 0,
            "biggest_gainer": ("", 0),
            "biggest_loser": ("", 0),
            "most_traded": ("", 0)
        }
        
        # Style definitions
        self.styles = {
            "gain": Style(color="green", bold=True),
            "loss": Style(color="red", bold=True),
            "neutral": Style(color="yellow"),
            "alert": Style(color="bright_red", blink=True, bold=True),
            "header": Style(color="cyan", bold=True),
            "timestamp": Style(color="grey50"),
            "coin_name": Style(color="bright_white", bold=True),
            "volume": Style(color="bright_blue"),
            "trade_buy": Style(color="bright_green"),
            "trade_sell": Style(color="bright_red")
        }
    
    def add_alert(self, message: str, level: str = "info"):
        """Add an alert to display"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.alerts.append(f"[{timestamp}] {message}")
    
    def calculate_changes(self):
        """Calculate price and volume changes"""
        current_time = time.time()
        
        for coin_id, coin in self.coins.items():
            # Initialize history if needed
            if coin_id not in self.price_history:
                self.price_history[coin_id] = deque(maxlen=30)  # ~1 min of data
                self.volume_history[coin_id] = deque(maxlen=30)
            
            # Record current price
            self.price_history[coin_id].append((current_time, coin.price_usd))
            self.volume_history[coin_id].append((current_time, coin.volume_usd))
            
            # Calculate 5-minute change if we have enough data
            if len(self.price_history[coin_id]) > 10:  # ~20 seconds
                old_price = self.price_history[coin_id][0][1]
                if old_price > 0:
                    change = ((coin.price_usd - old_price) / old_price) * 100
                    coin.price_change_5m = change
                    
                    # Alert on big moves
                    if abs(change) > Config.ALERT_PRICE_CHANGE:
                        direction = "🚀 PUMPING!" if change > 0 else "💥 DUMPING!"
                        self.add_alert(f"{coin.symbol}: {change:+.1f}% {direction}", "warning")
    
    def update_stats(self):
        """Update dashboard statistics"""
        if not self.coins:
            return
        
        # Basic stats
        self.stats["total_coins"] = len(self.coins)
        self.stats["total_volume_24h"] = sum(coin.volume_usd for coin in self.coins.values())
        self.stats["active_trades_5m"] = len([t for t in self.recent_trades 
                                             if time.time() - t.timestamp < 300])
        
        # Find extremes
        if self.coins:
            gainers = sorted(self.coins.values(), 
                           key=lambda x: x.price_change_5m, 
                           reverse=True)
            losers = sorted(self.coins.values(), 
                          key=lambda x: x.price_change_5m)
            traded = sorted(self.coins.values(), 
                          key=lambda x: x.trades_24h, 
                          reverse=True)
            
            if gainers:
                self.stats["biggest_gainer"] = (gainers[0].symbol, gainers[0].price_change_5m)
            if losers:
                self.stats["biggest_loser"] = (losers[0].symbol, losers[0].price_change_5m)
            if traded:
                self.stats["most_traded"] = (traded[0].symbol, traded[0].trades_24h)
    
    def create_header_panel(self) -> Panel:
        """Create the header panel"""
        uptime = timedelta(seconds=int(time.time() - self.start_time))
        updates_per_sec = self.total_updates / (time.time() - self.start_time) if self.total_updates > 0 else 0
        
        header_text = Text()
        header_text.append("🚀 ", style=self.styles["header"])
        header_text.append("ROBINPUMP.FUN ", style=self.styles["header"])
        header_text.append("LIVE TERMINAL DASHBOARD", style=self.styles["header"])
        
        stats_text = Text()
        stats_text.append(f"📈 Coins: {self.stats['total_coins']} ", style=self.styles["neutral"])
        stats_text.append(f"💰 24h Vol: ${self.stats['total_volume_24h']:,.0f} ", style=self.styles["volume"])
        stats_text.append(f"🔄 Updates: {self.total_updates} ", style=self.styles["neutral"])
        stats_text.append(f"⚡ {updates_per_sec:.1f}/s ", style=self.styles["gain"])
        stats_text.append(f"⏱️  {uptime}", style=self.styles["timestamp"])
        
        return Panel(
            Align.center(header_text + "\n" + stats_text),
            border_style="bright_cyan",
            title="[bold]THE 4th YEAR GUY KILLER[/bold]",
            subtitle=f"Last update: {datetime.now().strftime('%H:%M:%S')}"
        )
    
    def create_coins_table(self) -> Table:
        """Create the main coins table"""
        table = Table(
            title="🔥 LIVE MEME COINS",
            show_header=True,
            header_style="bold magenta",
            border_style="bright_white",
            title_style="bold yellow"
        )
        
        # Add columns
        table.add_column("#", style="dim", width=4)
        table.add_column("Symbol", style="bold cyan", width=10)
        table.add_column("Name", width=20)
        table.add_column("Price USD", justify="right", width=15)
        table.add_column("5m Change", justify="right", width=12)
        table.add_column("Volume 24h", justify="right", width=15)
        table.add_column("Trades", justify="right", width=10)
        table.add_column("Age", justify="right", width=10)
        
        # Sort coins by volume (most active first)
        sorted_coins = sorted(self.coins.values(), 
                            key=lambda x: x.volume_usd, 
                            reverse=True)[:Config.MAX_COINS_DISPLAY]
        
        for idx, coin in enumerate(sorted_coins, 1):
            # Determine style for change
            if coin.price_change_5m > 0:
                change_style = self.styles["gain"]
                change_symbol = "↗"
            elif coin.price_change_5m < 0:
                change_style = self.styles["loss"]
                change_symbol = "↘"
            else:
                change_style = self.styles["neutral"]
                change_symbol = "→"
            
            # Calculate coin age
            age_seconds = time.time() - coin.created_at
            if age_seconds < 3600:
                age = f"{int(age_seconds/60)}m"
            elif age_seconds < 86400:
                age = f"{int(age_seconds/3600)}h"
            else:
                age = f"{int(age_seconds/86400)}d"
            
            # Format price based on value
            if coin.price_usd >= 0.01:
                price_str = f"${coin.price_usd:.4f}"
            elif coin.price_usd >= 0.0001:
                price_str = f"${coin.price_usd:.6f}"
            else:
                price_str = f"${coin.price_usd:.8f}"
            
            table.add_row(
                str(idx),
                f"[bold]{coin.symbol}[/bold]",
                coin.name[:18],
                price_str,
                f"[{change_style}]{change_symbol} {coin.price_change_5m:+.1f}%[/]",
                f"${coin.volume_usd:,.0f}",
                str(coin.trades_24h),
                age
            )
        
        return table
    
    def create_trades_panel(self) -> Panel:
        """Create recent trades panel"""
        recent = list(self.recent_trades)[:10]  # Last 10 trades
        
        if not recent:
            content = Text("⏳ Waiting for trades...", style="dim")
        else:
            content = Text()
            for trade in recent:
                if trade.trade_type == "BUY":
                    trade_style = self.styles["trade_buy"]
                    direction = "🟢 BUY"
                else:
                    trade_style = self.styles["trade_sell"]
                    direction = "🔴 SELL"
                
                content.append(f"{direction} ", style=trade_style)
                content.append(f"{trade.coin_symbol} ", style="bold")
                content.append(f"${trade.price_usd:.8f} ", style="white")
                content.append(f"(${trade.amount_usd:.0f}) ", style="dim")
                content.append(f"{trade.time_ago}\n", style=self.styles["timestamp"])
        
        return Panel(
            content,
            title="⚡ RECENT TRADES",
            border_style="bright_yellow",
            height=12
        )
    
    def create_stats_panel(self) -> Panel:
        """Create statistics panel"""
        content = Text()
        
        # Top gainers/losers
        if self.stats["biggest_gainer"][0]:
            gainer_symbol, gainer_pct = self.stats["biggest_gainer"]
            content.append("🚀 Top Gainer: ", style="bold")
            content.append(f"{gainer_symbol} ", style=self.styles["gain"])
            content.append(f"{gainer_pct:+.1f}%\n", style=self.styles["gain"])
        
        if self.stats["biggest_loser"][0]:
            loser_symbol, loser_pct = self.stats["biggest_loser"]
            content.append("💥 Top Loser: ", style="bold")
            content.append(f"{loser_symbol} ", style=self.styles["loss"])
            content.append(f"{loser_pct:+.1f}%\n", style=self.styles["loss"])
        
        if self.stats["most_traded"][0]:
            traded_symbol, traded_count = self.stats["most_traded"]
            content.append("🔥 Most Traded: ", style="bold")
            content.append(f"{traded_symbol} ", style=self.styles["neutral"])
            content.append(f"({traded_count} trades)\n", style=self.styles["neutral"])
        
        # Add some alerts if available
        if self.alerts:
            content.append("\n🔔 Recent Alerts:\n", style="bold")
            for alert in list(self.alerts)[-3:]:  # Last 3 alerts
                content.append(f"  • {alert}\n", style="dim")
        
        return Panel(
            content,
            title="📊 STATS & ALERTS",
            border_style="bright_green",
            height=12
        )
    
    def create_layout(self) -> Layout:
        """Create the dashboard layout"""
        layout = Layout()
        
        # Split into main areas
        layout.split(
            Layout(name="header", size=3),
            Layout(name="main", ratio=1),
            Layout(name="footer", size=8)
        )
        
        # Split main area
        layout["main"].split_row(
            Layout(name="left", ratio=2),
            Layout(name="right", ratio=1)
        )
        
        # Split right area
        layout["right"].split(
            Layout(name="trades", ratio=1),
            Layout(name="stats", ratio=1)
        )
        
        # Update content
        layout["header"].update(self.create_header_panel())
        layout["left"].update(self.create_coins_table())
        layout["trades"].update(self.create_trades_panel())
        layout["stats"].update(self.create_stats_panel())
        
        # Footer with instructions
        footer_text = Text()
        footer_text.append("🛠️  ", style="bold")
        footer_text.append("Controls: ", style="bold cyan")
        footer_text.append("[Q]uit • [R]efresh • [A]lerts toggle • [F]ilter • [L]ogs\n", style="dim")
        footer_text.append("⚡ ", style="bold")
        footer_text.append("Data updates every 2 seconds • API calls: ", style="bold cyan")
        footer_text.append(f"{self.api.request_count}", style="bold")
        footer_text.append(" • Made with ❤️ by the 4th Year Guy Killers", style="magenta")
        
        layout["footer"].update(Panel(footer_text, border_style="grey50"))
        
        return layout
    
    async def update_data(self):
        """Update all data sources"""
        # Update coins
        new_coins = self.api.get_all_coins()
        if new_coins:
            for coin in new_coins:
                if coin.id in self.coins:
                    # Update existing coin
                    old_coin = self.coins[coin.id]
                    coin.price_change_5m = old_coin.price_change_5m
                    coin.last_trade_time = old_coin.last_trade_time
                self.coins[coin.id] = coin
            
            self.calculate_changes()
            self.update_stats()
        
        # Update recent trades
        new_trades = self.api.get_recent_trades(int(time.time()) - 300)
        if new_trades:
            for trade in new_trades:
                if trade.id not in [t.id for t in self.recent_trades]:
                    self.recent_trades.appendleft(trade)
                    self.total_trades += 1
                    
                    # Alert on big trades
                    if trade.amount_usd > 1000:  # $1k+ trades
                        self.add_alert(f"💎 BIG TRADE: {trade.coin_symbol} ${trade.amount_usd:,.0f}", "warning")
        
        self.last_update_time = time.time()
        self.total_updates += 1
    
    async def run(self):
        """Main dashboard loop"""
        self.console.clear()
        self.console.print(Text("\n" + "="*60, style="bold cyan"))
        self.console.print(Text("🚀 INITIALIZING ROBINPUMP.FUN LIVE DASHBOARD", style="bold bright_yellow"))
        self.console.print(Text("⚡ THE 4th YEAR GUY: 'IMPOSSIBLE IN 2 YEARS'", style="bold red"))
        self.console.print(Text("💀 US: 'HOLD MY BEER...'", style="bold green"))
        self.console.print(Text("="*60 + "\n", style="bold cyan"))
        
        # Initial data load
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            task = progress.add_task("Loading initial data...", total=None)
            await self.update_data()
            progress.update(task, completed=1)
        
        self.add_alert("Dashboard initialized successfully!", "success")
        self.add_alert("Tracking meme coins in real-time...", "info")
        
        # Start the live display
        with Live(self.create_layout(), console=self.console, screen=True, refresh_per_second=4) as live:
            try:
                while True:
                    start_time = time.time()
                    
                    # Update data
                    await self.update_data()
                    
                    # Update display
                    live.update(self.create_layout())
                    
                    # Calculate sleep time
                    elapsed = time.time() - start_time
                    sleep_time = max(0.1, Config.UPDATE_INTERVAL - elapsed)
                    await asyncio.sleep(sleep_time)
                    
            except KeyboardInterrupt:
                self.console.print("\n\n[bold red]Shutting down dashboard...[/bold red]")
                self.console.print(f"[green]✓ Total updates: {self.total_updates}[/green]")
                self.console.print(f"[green]✓ Total trades tracked: {self.total_trades}[/green]")
                self.console.print(f"[green]✓ API requests made: {self.api.request_count}[/green]")
                self.console.print("\n[bold yellow]The 4th Year Guy has been officially DESTROYED! 💥[/bold yellow]")

# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    """Entry point"""
    # Clear screen and show banner
    os.system('cls' if os.name == 'nt' else 'clear')
    
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║                                                              ║
    ║   ██████╗  ██████╗ ██████╗ ██╗███╗   ██╗██████╗ ██╗   ██╗   ║
    ║   ██╔══██╗██╔═══██╗██╔══██╗██║████╗  ██║██╔══██╗██║   ██║   ║
    ║   ██████╔╝██║   ██║██████╔╝██║██╔██╗ ██║██████╔╝██║   ██║   ║
    ║   ██╔══██╗██║   ██║██╔═══╝ ██║██║╚██╗██║██╔═══╝ ██║   ██║   ║
    ║   ██║  ██║╚██████╔╝██║     ██║██║ ╚████║██║     ╚██████╔╝   ║
    ║   ╚═╝  ╚═╝ ╚═════╝ ╚═╝     ╚═╝╚═╝  ╚═══╝╚═╝      ╚═════╝    ║
    ║                                                              ║
    ║                  TERMINAL DASHBOARD v1.0                     ║
    ║               "The 4th Year Guy Annihilator"                 ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    
    time.sleep(1)
    
    # Check dependencies
    try:
        import rich
    except ImportError:
        print("[ERROR] Required packages not installed!")
        print("Run: pip install -r requirements.txt")
        print("Required: requests rich python-dotenv colorama aiohttp")
        sys.exit(1)
    
    # Run dashboard
    dashboard = RobinPumpDashboard()
    
    # Handle graceful shutdown
    def signal_handler(sig, frame):
        print("\n[!] Shutdown signal received")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    # Run async main loop
    asyncio.run(dashboard.run())

if __name__ == "__main__":
    main()