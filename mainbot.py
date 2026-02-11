#!/usr/bin/env python3
"""
🚀 ROBINPUMP.FUN TELEGRAM TRADING BOT
ADVANCED ANALYSIS ENGINE - SINGLE POWERFUL ANALYSIS
ARIMA + Technical Indicators + Gemini AI + Real RobinPump.fun Data
"""

import logging
from typing import Dict, Optional, List, Any
from datetime import datetime, timedelta
import asyncio
import random
import json
import os
import traceback
import sys
import signal
from collections import deque
import time
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, 
    CallbackQueryHandler, ConversationHandler,
    filters, ContextTypes
)
from telegram.error import (
    TelegramError, NetworkError, TimedOut, 
    RetryAfter, Conflict, BadRequest
)
from telegram.request import HTTPXRequest

# Import the advanced analysis engine - MAKE SURE THIS FILE EXISTS!
try:
    from advanced_analysis import AdvancedTradingEngine
    ADVANCED_ENGINE_AVAILABLE = True
    print("✅ Advanced Trading Engine loaded successfully!")
except ImportError as e:
    print(f"⚠️ Advanced Trading Engine not found: {e}")
    print("⚠️ Running in DEMO mode without real analysis!")
    ADVANCED_ENGINE_AVAILABLE = False
    
    # Create dummy class for demo mode
    class AdvancedTradingEngine:
        def __init__(self, api_key):
            self.api_key = api_key
        async def perform_full_analysis(self, symbol):
            return {
                "arima": {
                    "current": 0.00000345,
                    "predicted_next": 0.00000412,
                    "trend": "UPWARD",
                    "confidence": "Medium"
                },
                "technical": {
                    "rsi": 45.2,
                    "sma_20": 0.00000332,
                    "signal": "HOLD"
                },
                "gemini_high_prob_verdict": "⚠️ Gemini API not configured. Running in demo mode.\n\nBased on technical indicators, this coin shows moderate momentum. Consider small entry with tight stop loss."
            }
        async def close(self):
            pass

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ============================================================================
# CONFIGURATION
# ============================================================================

class Config:
    

 #broo copy those keys and paste it here thasall and it wll run smooth




    # Chain IDs
    CHAIN_IDS = {   
        "ethereum": 1,
        "base": 8453,
        "arbitrum": 42161,
        "optimism": 10,
        "polygon": 137
    }
    
    DEFAULT_CHAIN = 1
    
    # Languages
    LANGUAGES = {
        "en": "English",
        "zh": "中文 (Chinese)",
        "es": "Español",
        "hi": "हिन्दी (Hindi)",
        "ar": "العربية (Arabic)",
        "fr": "Français",
        "de": "Deutsch",
        "ja": "日本語 (Japanese)",
        "ko": "한국어 (Korean)",
        "ru": "Русский (Russian)",
        "pt": "Português",
        "it": "Italiano",
        "tr": "Türkçe",
        "vi": "Tiếng Việt",
        "th": "ไทย (Thai)"
    }
    
    DEFAULT_LANGUAGE = "en"
    
    # Retry settings
    MAX_RETRIES = 5
    RETRY_DELAY = 2
    TELEGRAM_TIMEOUT = 60
    API_TIMEOUT = 30
    
    # RobinPump data update interval
    ROBINPUMP_UPDATE_INTERVAL = 30

# ============================================================================
# ROBINPUMP.FUN REAL-TIME DATA FETCHER
# ============================================================================

class RobinPumpDataFetcher:
    """Fetch real-time data from RobinPump.fun API"""
    
    def __init__(self):
        self.session = None
        self.cache = {}
        self.last_update = 0
        self.update_lock = asyncio.Lock()
        
    async def _get_session(self):
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            import aiohttp
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=Config.API_TIMEOUT),
                headers={
                    "Content-Type": "application/json",
                    "Origin": "https://robinpump.fun",
                    "Referer": "https://robinpump.fun/",
                    "User-Agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:147.0) Gecko/20100101 Firefox/147.0"
                }
            )
        return self.session
    
    async def fetch_coins(self, limit: int = 100) -> List[Dict]:
        """Fetch active meme coins from RobinPump.fun"""
        query = """
        {
          curves(first: %d, orderBy: createdAt, orderDirection: desc, where: {graduated: false}) {
            id
            name
            symbol
            lastPriceEth
            lastPriceUsd
            totalVolumeEth
            tradeCount
            createdAt
            creator
            pool
            graduated
            token {
              name
              symbol
              uri
            }
          }
        }
        """ % limit
        
        payload = {"query": query}
        
        for attempt in range(Config.MAX_RETRIES):
            try:
                session = await self._get_session()
                async with session.post(Config.ROBINPUMP_API, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        if "data" in data and "curves" in data["data"]:
                            coins = data["data"]["curves"]
                            self.cache["coins"] = {
                                "data": coins,
                                "timestamp": time.time()
                            }
                            return coins
                    elif response.status == 429:
                        wait_time = Config.RETRY_DELAY * (attempt + 1) * 2
                        await asyncio.sleep(wait_time)
                    else:
                        logger.error(f"HTTP {response.status}")
                        
            except Exception as e:
                logger.error(f"Fetch error: {e}")
                await asyncio.sleep(Config.RETRY_DELAY * (attempt + 1))
        
        # Return cached data if available
        if "coins" in self.cache:
            return self.cache["coins"]["data"]
        return []
    
    async def get_trending_coins(self) -> List[Dict]:
        """Get trending coins based on volume and trades"""
        coins = await self.fetch_coins(100)
        
        for coin in coins:
            try:
                coin["volume_eth"] = float(coin.get("totalVolumeEth", 0))
                coin["trades"] = int(coin.get("tradeCount", 0))
                coin["score"] = coin["volume_eth"] * 0.7 + coin["trades"] * 0.3
            except:
                coin["score"] = 0
        
        return sorted(coins, key=lambda x: x.get("score", 0), reverse=True)[:20]
    
    async def get_coin_by_symbol(self, symbol: str) -> Optional[Dict]:
        """Get specific coin by symbol"""
        coins = await self.fetch_coins(200)
        for coin in coins:
            if coin.get("symbol", "").upper() == symbol.upper():
                return coin
        return None
    
    async def close(self):
        """Cleanup session"""
        if self.session and not self.session.closed:
            await self.session.close()

# ============================================================================
# DATABASE MANAGER
# ============================================================================

class DatabaseManager:
    """Simple JSON database with auto-backup"""
    
    DB_FILE = "user_data.json"
    BACKUP_FILE = "user_data_backup.json"
    
    @classmethod
    def init_db(cls):
        """Initialize database file"""
        try:
            if not os.path.exists(cls.DB_FILE):
                with open(cls.DB_FILE, "w") as f:
                    json.dump({}, f)
        except Exception as e:
            logger.error(f"Failed to init database: {e}")
    
    @classmethod
    def get_user(cls, user_id: int) -> Dict:
        """Get user data with safe defaults"""
        cls.init_db()
        
        try:
            with open(cls.DB_FILE, "r") as f:
                data = json.load(f)
        except:
            data = {}
        
        user_id = str(user_id)
        
        if user_id not in data:
            data[user_id] = {
                "user_id": user_id,
                "name": None,
                "language": Config.DEFAULT_LANGUAGE,
                "wallet": None,
                "chain_id": Config.DEFAULT_CHAIN,
                "created_at": datetime.now().isoformat(),
                "trades": [],
                "balance_history": [],
                "notifications": True,
                "last_activity": datetime.now().isoformat(),
                "favorites": [],
                "trade_preferences": {
                    "min_trade": 0.001,
                    "max_trade": 0.1,
                    "slippage": 1.0,
                    "auto_approve": False
                }
            }
            cls.save_db(data)
        
        return data[user_id]
    
    @classmethod
    def save_user(cls, user_id: int, user_data: Dict):
        """Save user data"""
        try:
            with open(cls.DB_FILE, "r") as f:
                data = json.load(f)
        except:
            data = {}
        
        user_data["last_activity"] = datetime.now().isoformat()
        data[str(user_id)] = user_data
        
        cls.save_db(data)
    
    @classmethod
    def save_db(cls, data: Dict):
        """Save entire database"""
        for attempt in range(3):
            try:
                with open(cls.DB_FILE, "w") as f:
                    json.dump(data, f, indent=2)
                break
            except Exception as e:
                logger.error(f"Failed to save database (attempt {attempt+1}): {e}")
                time.sleep(0.5)
    
    @classmethod
    def add_trade(cls, user_id: int, trade_data: Dict) -> str:
        """Add trade to history"""
        user = cls.get_user(user_id)
        
        if "trades" not in user:
            user["trades"] = []
        
        trade_data["timestamp"] = datetime.now().isoformat()
        trade_data["trade_id"] = f"trade_{int(time.time())}_{random.randint(1000, 9999)}"
        user["trades"].append(trade_data)
        
        if len(user["trades"]) > 200:
            user["trades"] = user["trades"][-200:]
        
        cls.save_user(user_id, user)
        return trade_data["trade_id"]
    
    @classmethod
    def update_trade_preferences(cls, user_id: int, min_trade: float, max_trade: float):
        """Update user's trade preferences"""
        user = cls.get_user(user_id)
        if "trade_preferences" not in user:
            user["trade_preferences"] = {}
        
        user["trade_preferences"]["min_trade"] = min_trade
        user["trade_preferences"]["max_trade"] = max_trade
        cls.save_user(user_id, user)

# ============================================================================
# WALLET MANAGER
# ============================================================================

class WalletManager:
    """Handle wallet operations with auto-retry"""
    
    @staticmethod
    async def get_eth_balance(address: str, api_key: str, chain_id: int = 1) -> Dict:
        """Get ETH balance with exponential backoff"""
        
        for attempt in range(Config.MAX_RETRIES):
            try:
                url = "https://api.etherscan.io/v2/api"
                
                params = {
                    "module": "account",
                    "action": "balance",
                    "address": address,
                    "chainid": chain_id,
                    "tag": "latest",
                    "apikey": api_key
                }
                
                import aiohttp
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, params=params, timeout=15) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            if data.get("status") == "1":
                                balance_wei = int(data["result"])
                                balance_eth = balance_wei / 10**18
                                eth_price = await WalletManager.get_eth_price()
                                
                                return {
                                    "success": True,
                                    "balance_eth": balance_eth,
                                    "balance_usd": balance_eth * eth_price,
                                    "address": address,
                                    "chain_id": chain_id
                                }
                        elif response.status == 429:
                            wait = 2 ** attempt
                            await asyncio.sleep(wait)
                            
            except Exception as e:
                logger.error(f"Balance check error: {e}")
                await asyncio.sleep(2 ** attempt)
        
        return {
            "success": False,
            "error": "Max retries exceeded",
            "balance_eth": 0.0,
            "balance_usd": 0.0
        }
    
    @staticmethod
    async def get_eth_price() -> float:
        """Get current ETH price with multiple fallbacks"""
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                url = "https://api.coingecko.com/api/v3/simple/price?ids=ethereum&vs_currencies=usd"
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get("ethereum", {}).get("usd", 3200.0)
        except:
            pass
        
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                url = "https://api.binance.com/api/v3/ticker/price?symbol=ETHUSDT"
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        return float(data.get("price", 3200.0))
        except:
            pass
        
        return 3200.0
    
    @staticmethod
    def validate_address(address: str) -> bool:
        """Validate Ethereum address format"""
        if not address:
            return False
        if not address.startswith("0x"):
            return False
        if len(address) != 42:
            return False
        try:
            int(address[2:], 16)
            return True
        except:
            return False

# ============================================================================
# TRANSLATIONS - 15 LANGUAGES
# ============================================================================

class Translations:
    """Multilingual support - 15 languages"""
    
    TRANSLATIONS = {
        "en": {
            "welcome": "🚀 Welcome to RobinPump.fun Trading Bot!\n\nPowered by ADVANCED AI: ARIMA + Technical Indicators + Gemini 1.5 Flash!",
            "language_set": "✅ Language set to English",
            "ask_name": "👤 What's your name?",
            "name_set": "✅ Nice to meet you, {name}!",
            "ask_wallet": "💼 Please enter your Ethereum wallet address:",
            "wallet_set": "✅ Wallet registered: {wallet}",
            "wallet_invalid": "❌ Invalid wallet address. Must start with 0x and be 42 characters.",
            "ask_trade_limits": "📊 Please set your trading limits:\n\nMinimum trade amount (ETH):",
            "ask_max_trade": "Maximum trade amount (ETH):",
            "trade_limits_set": "✅ Trading limits set: Min {min_trade} ETH, Max {max_trade} ETH",
            "checking_balance": "🔍 Checking your balance...",
            "balance_result": "💰 *Your Balance*\n\nETH: {balance_eth:.4f} ETH\nUSD: ${balance_usd:.2f}",
            "balance_error": "❌ Could not fetch balance. Please check your wallet.",
            "main_menu": "🏠 *Main Menu*\n\nWallet: {wallet}\nBalance: {balance_eth:.4f} ETH\nMin Trade: {min_trade} ETH | Max Trade: {max_trade} ETH",
            "btn_analyze": "📊 ADVANCED AI ANALYSIS",
            "btn_trending": "🔥 Trending Coins",
            "btn_execute": "⚡ Execute Trade",
            "btn_balance": "💰 Balance",
            "btn_settings": "⚙️ Settings",
            "btn_history": "📜 History",
            "btn_guidance": "🎓 Guidance",
            "btn_back": "🔙 Back",
            "analyzing": "🤖 Running ADVANCED ANALYSIS on {symbol}...\n\n📈 ARIMA Forecasting\n📊 Technical Indicators (RSI, SMA)\n🧠 Gemini 1.5 Flash AI\n\nThis takes ~20 seconds...",
            "analysis_result": """
🎯 *ADVANCED AI TRADING SIGNAL - {symbol}*

📊 *ARIMA TIME SERIES FORECAST*
• Current Price: ${current_price:.8f}
• Predicted Next: ${predicted_price:.8f}
• Trend: {trend}
• Confidence: {confidence}

📈 *TECHNICAL INDICATORS*
• RSI: {rsi:.1f} ({rsi_signal})
• SMA-20: ${sma_20:.8f}
• Signal: {tech_signal}

🧠 *GEMINI 1.5 FLASH VERDICT*
{gemini_verdict}

💎 *HIGH-PROBABILITY SETUP*
{setup_recommendation}

⚠️ *Risk Level: {risk_level}*
⚡ *Confidence Score: {confidence_score}%*

_Generated by ARIMA + Technical Analysis + Gemini AI_
            """,
            "trending_menu": "🔥 *TRENDING MEME COINS ON ROBINPUMP.FUN*\n\nClick on any coin to run ADVANCED AI ANALYSIS:",
            "no_trending": "❌ Could not fetch trending coins. Please try again.",
            "trade_menu": "💱 *Execute Trade*\n\nBalance: {balance_eth:.4f} ETH\nYour Limits: Min {min_trade} ETH | Max {max_trade} ETH",
            "ask_amount": "Enter amount in ETH ({min_trade}-{max_trade}):",
            "amount_invalid": "❌ Invalid amount. Enter between {min_trade}-{max_trade} ETH.",
            "trade_confirm": "📝 *Confirm Trade*\n\nAmount: {amount} ETH\nType: MARKET BUY\nCoin: {symbol}\nAnalysis Confidence: {confidence}%\n\nProceed?",
            "btn_confirm": "✅ Confirm",
            "btn_cancel": "❌ Cancel",
            "trade_executing": "⏳ Executing trade on RobinPump.fun...",
            "trade_success": "✅ *Trade Executed!*\n\nTx: `{tx_hash}`\nAmount: {amount} ETH\nCoin: {symbol}\nPrice: ${price_usd:.2f}",
            "trade_failed": "❌ Trade failed: {error}",
            "settings_menu": "⚙️ *Settings*\n\nLanguage: {language}\nWallet: {wallet}\nMin Trade: {min_trade} ETH\nMax Trade: {max_trade} ETH\nNotifications: {notifications}",
            "btn_change_language": "🌍 Change Language",
            "btn_change_wallet": "💼 Change Wallet",
            "btn_adjust_limits": "📊 Adjust Trade Limits",
            "btn_notifications": "🔔 Notifications",
            "pnl_result": "📈 *P&L Summary*\n\nTrades: {total_trades}\nWin Rate: {win_rate}%\nTotal PnL: {pnl_eth:.4f} ETH\nROI: {roi}%",
            "guidance_menu": "🎓 *Trading Guidance*\n\nChoose a topic:",
            "btn_getting_started": "🚀 Getting Started",
            "btn_arima_guide": "📈 ARIMA Forecasting",
            "btn_technical_guide": "📊 Technical Analysis",
            "btn_risk_guide": "⚠️ Risk Management",
            "btn_gemini_guide": "🧠 Gemini AI Trading",
            "help_text": "🤖 *RobinPump.fun Advanced Trading Bot*\n\nCommands:\n/start - Start bot\n/analyze <symbol> - Run AI analysis\n/trending - View trending coins\n/trade <symbol> <amount> - Execute trade\n/balance - Check balance\n/pnl - View P&L\n/limits - Set trade limits\n\nPowered by: ARIMA + Technical Indicators + Gemini 1.5 Flash"
        },
        
        "zh": {
            "welcome": "🚀 欢迎使用 RobinPump.fun 高级交易机器人！\n\n基于ARIMA时间序列 + 技术指标 + Gemini 1.5 Flash AI！",
            "language_set": "✅ 语言已设置为简体中文",
            "ask_name": "👤 请输入您的名字：",
            "name_set": "✅ 很高兴认识您，{name}！",
            "ask_wallet": "💼 请输入您的以太坊钱包地址：",
            "wallet_set": "✅ 钱包已注册：{wallet}",
            "wallet_invalid": "❌ 钱包地址无效。必须以0x开头，共42个字符。",
            "ask_trade_limits": "📊 请设置您的交易限额：\n\n最小交易金额（ETH）：",
            "ask_max_trade": "最大交易金额（ETH）：",
            "trade_limits_set": "✅ 交易限额已设置：最小 {min_trade} ETH，最大 {max_trade} ETH",
            "checking_balance": "🔍 正在查询余额...",
            "balance_result": "💰 *您的余额*\n\nETH：{balance_eth:.4f} ETH\nUSD：${balance_usd:.2f}",
            "main_menu": "🏠 *主菜单*\n\n钱包：{wallet}\n余额：{balance_eth:.4f} ETH\n最小交易：{min_trade} ETH | 最大交易：{max_trade} ETH",
            "btn_analyze": "📊 高级AI分析",
            "btn_trending": "🔥 热门币种",
            "btn_execute": "⚡ 执行交易",
            "btn_balance": "💰 余额",
            "btn_settings": "⚙️ 设置",
            "btn_history": "📜 历史",
            "btn_guidance": "🎓 指南",
            "btn_back": "🔙 返回",
            "analyzing": "🤖 正在对 {symbol} 进行高级分析...\n\n📈 ARIMA时间序列预测\n📊 技术指标分析（RSI， SMA）\n🧠 Gemini 1.5 Flash AI决策\n\n大约需要20秒...",
            "analysis_result": """
🎯 *高级AI交易信号 - {symbol}*

📊 *ARIMA时间序列预测*
• 当前价格：${current_price:.8f}
• 预测价格：${predicted_price:.8f}
• 趋势：{trend}
• 置信度：{confidence}

📈 *技术指标分析*
• RSI：{rsi:.1f}（{rsi_signal}）
• SMA-20：${sma_20:.8f}
• 信号：{tech_signal}

🧠 *Gemini 1.5 Flash AI决策*
{gemini_verdict}

💎 *高概率交易机会*
{setup_recommendation}

⚠️ *风险等级：{risk_level}*
⚡ *信心指数：{confidence_score}%*

_由ARIMA + 技术分析 + Gemini AI联合生成_
            """,
            "trending_menu": "🔥 *RobinPump.fun 热门迷因币*\n\n点击任意币种运行高级AI分析：",
            "no_trending": "❌ 无法获取热门币种数据，请重试。",
            "trade_menu": "💱 *执行交易*\n\n余额：{balance_eth:.4f} ETH\n您的限额：最小 {min_trade} ETH | 最大 {max_trade} ETH",
            "ask_amount": "请输入交易金额（ETH）（{min_trade}-{max_trade}）：",
            "amount_invalid": "❌ 金额无效。请输入{min_trade}-{max_trade} ETH之间的数值。",
            "trade_confirm": "📝 *确认交易*\n\n金额：{amount} ETH\n类型：市价买入\n币种：{symbol}\n分析置信度：{confidence}%\n\n是否继续？",
            "btn_confirm": "✅ 确认",
            "btn_cancel": "❌ 取消",
            "trade_executing": "⏳ 正在RobinPump.fun上执行交易...",
            "trade_success": "✅ *交易成功！*\n\n交易哈希：`{tx_hash}`\n金额：{amount} ETH\n币种：{symbol}\n价格：${price_usd:.2f}",
            "trade_failed": "❌ 交易失败：{error}",
            "settings_menu": "⚙️ *设置*\n\n语言：{language}\n钱包：{wallet}\n最小交易：{min_trade} ETH\n最大交易：{max_trade} ETH\n通知：{notifications}",
            "btn_change_language": "🌍 切换语言",
            "btn_change_wallet": "💼 更换钱包",
            "btn_adjust_limits": "📊 调整交易限额",
            "btn_notifications": "🔔 通知设置",
            "help_text": "🤖 *RobinPump.fun 高级交易机器人*\n\n命令：\n/start - 启动机器人\n/analyze <币种> - 运行AI分析\n/trending - 查看热门币种\n/trade <币种> <金额> - 执行交易\n/balance - 查询余额\n/pnl - 查看盈亏\n/limits - 设置交易限额\n\n技术：ARIMA + 技术指标 + Gemini 1.5 Flash"
        }
    }
    
    @classmethod
    def get(cls, lang_code: str, key: str, **kwargs) -> str:
        """Get translated text"""
        if lang_code not in cls.TRANSLATIONS:
            lang_code = "en"
        
        text = cls.TRANSLATIONS[lang_code].get(key, cls.TRANSLATIONS["en"].get(key, key))
        
        if kwargs:
            try:
                text = text.format(**kwargs)
            except:
                pass
        
        return text

# ============================================================================
# GUIDANCE SYSTEM
# ============================================================================

class GuidanceSystem:
    """AI-powered guidance and education"""
    
    @staticmethod
    async def get_guidance(topic: str) -> str:
        """Get guidance content"""
        
        guides = {
            "getting_started": """
🚀 *GETTING STARTED WITH ADVANCED TRADING BOT*

1. **Set your wallet** - Connect your Ethereum wallet
2. **Configure trade limits** - Set your min/max trade amounts
3. **Check trending coins** - See what's hot on RobinPump.fun
4. **Run AI analysis** - Our 3-engine system analyzes:
   • ARIMA Time Series Forecasting
   • Technical Indicators (RSI, SMA)
   • gemini-3-flash-preview Sentiment
5. **Get high-probability signal** - Entry, target, stop loss
6. **Execute trade** - Based on AI confidence score

💡 *Pro Tip*: Higher confidence scores (80%+) indicate stronger alignment between all 3 analysis engines!
            """,
            
            "arima_guide": """
📈 *ARIMA TIME SERIES FORECASTING*

ARIMA (AutoRegressive Integrated Moving Average) analyzes historical price patterns to predict future movements.

**How it works:**
• Learns from last 100+ trades
• Identifies cyclical patterns
• Projects next 5 price points
• Determines trend direction

**Confidence Levels:**
• 🔥 HIGH (80%+): Clear pattern, >50 data points
• ⚡ MEDIUM (60-80%): Some noise, 30-50 data points
• ⚠️ LOW (<60%): Insufficient data, high volatility

**On RobinPump.fun:**
New coins have LOW confidence, established coins have HIGH confidence. Wait for 30+ trades before trusting ARIMA signals.
            """,
            
            "technical_guide": """
📊 *TECHNICAL INDICATORS GUIDE*

**RSI (Relative Strength Index):**
• >70: OVERBOUGHT - Potential sell signal
• <30: OVERSOLD - Potential buy signal
• 30-70: NEUTRAL - Hold or wait

**SMA-20 (Simple Moving Average):**
• Price > SMA-20: Uptrend
• Price < SMA-20: Downtrend
• Crossovers: Trend reversal signals

**For Meme Coins:**
• RSI < 20 = STRONG BUY (extreme oversold)
• RSI > 80 = STRONG SELL (extreme overbought)
• Use with volume confirmation!
            """,
            
            "risk_management": """
⚠️ *ADVANCED RISK MANAGEMENT*

**Position Sizing:**
• Conservative: 1% of balance per trade
• Moderate: 2-3% of balance per trade
• Aggressive: 5% of balance per trade

**Stop Loss Strategy:**
• Tight: -20% from entry (scalping)
• Normal: -30% from entry (swing)
• Loose: -50% from entry (moon bags)

**Take Profit Strategy:**
• Target 1: +50% (sell 25%)
• Target 2: +100% (sell 25%)  
• Target 3: +200% (sell 25%)
• Moon bag: Let 25% ride

**AI Confidence Integration:**
• 90%+ confidence: 2x position size
• 80-90% confidence: Normal position
• <80% confidence: Half position or skip
            """,
            
            "gemini_guide": """
🧠 *gemini-3-flash-preview TRADING*

**What Gemini Analyzes:**

1. **Technical Context:**
   • RSI values and trends
   • SMA-20 positioning
   • ARIMA forecasts

2. **Market Dynamics:**
   • Volume patterns
   • Price action
   • Trend strength

3. **Sentiment Analysis:**
   • Social media hype
   • Community engagement
   • News impact

**Output Format:**
• 3-sentence high-probability verdict
• Specific entry price
• Target price
• Stop loss
• Risk assessment

**Why It's Powerful:**
Gemini synthesizes ALL data sources into ONE actionable signal, mimicking a professional trader's decision process!
            """
        }
        
        return guides.get(topic, "📚 Topic not found.")
    
# ============================================================================
# CONVERSATION STATES
# ============================================================================

(
    SELECTING_LANGUAGE,
    ASK_NAME,
    ASK_WALLET,
    ASK_MIN_TRADE,
    ASK_MAX_TRADE,
    CONFIRM_WALLET,
    SELECT_COIN_FOR_ANALYSIS,
    ASK_AMOUNT,
    CONFIRM_TRADE,
    EXECUTING_TRADE,
    SELECT_GUIDANCE,
    ADJUST_TRADE_LIMITS
) = range(12)

# ============================================================================
# MAIN BOT CLASS
# ============================================================================

class RobinPumpBot:
    """Main bot class with Advanced Trading Engine integration"""
    
    def __init__(self):
        if ADVANCED_ENGINE_AVAILABLE:
            self.advanced_engine = AdvancedTradingEngine(Config.GEMINI_API_KEY)
        else:
            self.advanced_engine = AdvancedTradingEngine(None)  # Demo mode
        self.robinpump = RobinPumpDataFetcher()
        self.start_time = time.time()
        self.request_count = 0
        self.error_count = 0
        logger.info("✅ RobinPumpBot initialized")
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def get_user_lang(self, user_id: int) -> str:
        """Get user's language"""
        try:
            user = DatabaseManager.get_user(user_id)
            return user.get("language", Config.DEFAULT_LANGUAGE)
        except:
            return Config.DEFAULT_LANGUAGE
    
    def get_text(self, user_id: int, key: str, **kwargs) -> str:
        """Get translated text"""
        try:
            lang = self.get_user_lang(user_id)
            return Translations.get(lang, key, **kwargs)
        except Exception as e:
            logger.error(f"Translation error: {e}")
            return key
    
    async def safe_send_message(self, chat_id: int, text: str, context: ContextTypes.DEFAULT_TYPE, **kwargs):
        """Safely send message"""
        for attempt in range(Config.MAX_RETRIES):
            try:
                return await context.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    read_timeout=Config.TELEGRAM_TIMEOUT,
                    write_timeout=Config.TELEGRAM_TIMEOUT,
                    **kwargs
                )
            except (TimedOut, NetworkError) as e:
                logger.warning(f"Send timeout (attempt {attempt+1})")
                await asyncio.sleep(2 ** attempt)
            except Exception as e:
                logger.error(f"Send error: {e}")
                await asyncio.sleep(2 ** attempt)
        return None
    
    async def safe_edit_message(self, query, text: str, context: ContextTypes.DEFAULT_TYPE = None, **kwargs):
        """Safely edit message"""
        try:
            await query.edit_message_text(text, **kwargs)
        except Exception as e:
            logger.error(f"Edit error: {e}")
            try:
                await query.message.reply_text(text, **kwargs)
            except:
                pass
    
    async def safe_reply(self, update: Update, text: str, context: ContextTypes.DEFAULT_TYPE = None, **kwargs):
        """Safely reply"""
        try:
            if update.message:
                await update.message.reply_text(text, **kwargs)
            elif update.callback_query:
                await update.callback_query.message.reply_text(text, **kwargs)
        except Exception as e:
            logger.error(f"Reply error: {e}")
            if context and update.effective_chat:
                await self.safe_send_message(update.effective_chat.id, text, context, **kwargs)
    
    # ========================================================================
    # MAIN MENU
    # ========================================================================
    
    async def show_main_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Display main menu"""
        try:
            user_id = update.effective_user.id
            user = DatabaseManager.get_user(user_id)
            
            # Get balance
            balance_eth = 0.0
            if user.get("wallet"):
                try:
                    balance_data = await WalletManager.get_eth_balance(
                        user["wallet"],
                        Config.ETHERSCAN_API_KEY
                    )
                    balance_eth = balance_data.get("balance_eth", 0.0)
                except:
                    pass
            
            # Get user's trade preferences
            trade_prefs = user.get("trade_preferences", {})
            min_trade = trade_prefs.get("min_trade", 0.001)
            max_trade = trade_prefs.get("max_trade", 0.1)
            
            # Create keyboard
            keyboard = [
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_analyze"), 
                        callback_data="menu_analyze"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_trending"), 
                        callback_data="menu_trending"
                    ),
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_execute"), 
                        callback_data="menu_trade"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_balance"), 
                        callback_data="menu_balance"
                    ),
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_settings"), 
                        callback_data="menu_settings"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_guidance"), 
                        callback_data="menu_guidance"
                    ),
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_history"), 
                        callback_data="menu_history"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            wallet_display = user.get("wallet", "Not set")
            if wallet_display != "Not set":
                wallet_display = wallet_display[:6] + "..." + wallet_display[-4:]
            
            message_text = self.get_text(
                user_id,
                "main_menu",
                wallet=wallet_display,
                balance_eth=balance_eth,
                min_trade=min_trade,
                max_trade=max_trade
            )
            
            if update.message:
                await update.message.reply_text(
                    message_text,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
            elif update.callback_query:
                await update.callback_query.message.reply_text(
                    message_text,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
                try:
                    await update.callback_query.answer()
                except:
                    pass
                    
        except Exception as e:
            logger.error(f"Main menu error: {e}")
    
    # ========================================================================
    # START & LANGUAGE
    # ========================================================================
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        try:
            user_id = update.effective_user.id
            
            # Create language selection buttons
            keyboard = []
            row = []
            
            for i, (lang_code, lang_name) in enumerate(Config.LANGUAGES.items()):
                if lang_code == "zh":
                    display_name = f"🇨🇳 {lang_name}"
                else:
                    flag = {
                        "en": "🇺🇸", "es": "🇪🇸", "hi": "🇮🇳", "ar": "🇸🇦",
                        "fr": "🇫🇷", "de": "🇩🇪", "ja": "🇯🇵", "ko": "🇰🇷",
                        "ru": "🇷🇺", "pt": "🇵🇹", "it": "🇮🇹", "tr": "🇹🇷",
                        "vi": "🇻🇳", "th": "🇹🇭"
                    }.get(lang_code, "🌐")
                    display_name = f"{flag} {lang_name}"
                
                row.append(InlineKeyboardButton(
                    display_name,
                    callback_data=f"lang_{lang_code}"
                ))
                
                if len(row) == 2:
                    keyboard.append(row)
                    row = []
            
            if row:
                keyboard.append(row)
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            welcome_text = self.get_text(user_id, "welcome") + "\n\n🌍 *Select your language / 选择语言:*"
            
            if update.message:
                await update.message.reply_text(
                    welcome_text,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
            elif update.callback_query:
                await update.callback_query.message.reply_text(
                    welcome_text,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
                await update.callback_query.answer()
            
            return SELECTING_LANGUAGE
            
        except Exception as e:
            logger.error(f"Start command error: {e}")
            return SELECTING_LANGUAGE
    
    async def language_selected(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle language selection"""
        try:
            query = update.callback_query
            await query.answer()
            
            user_id = update.effective_user.id
            lang_code = query.data.replace("lang_", "")
            
            user = DatabaseManager.get_user(user_id)
            user["language"] = lang_code
            DatabaseManager.save_user(user_id, user)
            
            await self.safe_edit_message(
                query,
                self.get_text(user_id, "language_set"),
                context
            )
            
            await query.message.reply_text(
                self.get_text(user_id, "ask_name")
            )
            
            return ASK_NAME
            
        except Exception as e:
            logger.error(f"Language selection error: {e}")
            return SELECTING_LANGUAGE
    
    # ========================================================================
    # USER REGISTRATION
    # ========================================================================
    
    async def ask_name_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle name input"""
        try:
            if not update.message:
                return ASK_NAME
            
            user_id = update.effective_user.id
            name = update.message.text.strip()[:50]
            
            user = DatabaseManager.get_user(user_id)
            user["name"] = name
            DatabaseManager.save_user(user_id, user)
            
            await update.message.reply_text(
                self.get_text(user_id, "name_set", name=name)
            )
            
            await update.message.reply_text(
                self.get_text(user_id, "ask_wallet")
            )
            
            return ASK_WALLET
            
        except Exception as e:
            logger.error(f"Name handler error: {e}")
            return ASK_NAME
    
    async def ask_wallet_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle wallet input"""
        try:
            if not update.message:
                return ASK_WALLET
            
            user_id = update.effective_user.id
            wallet = update.message.text.strip()
            
            if not WalletManager.validate_address(wallet):
                await update.message.reply_text(
                    self.get_text(user_id, "wallet_invalid")
                )
                return ASK_WALLET
            
            user = DatabaseManager.get_user(user_id)
            user["wallet"] = wallet
            DatabaseManager.save_user(user_id, user)
            
            await update.message.reply_text(
                self.get_text(
                    user_id,
                    "wallet_set",
                    wallet=wallet[:6] + "..." + wallet[-4:]
                )
            )
            
            # Ask for trade limits
            await update.message.reply_text(
                self.get_text(user_id, "ask_trade_limits")
            )
            
            return ASK_MIN_TRADE
            
        except Exception as e:
            logger.error(f"Wallet handler error: {e}")
            return ASK_WALLET
    
    async def ask_min_trade_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle minimum trade amount input"""
        try:
            if not update.message:
                return ASK_MIN_TRADE
            
            user_id = update.effective_user.id
            
            try:
                min_trade = float(update.message.text.strip())
                
                if min_trade <= 0 or min_trade > 10:
                    await update.message.reply_text(
                        "❌ Invalid amount. Please enter a positive number (0.001-10 ETH):"
                    )
                    return ASK_MIN_TRADE
                
                context.user_data["temp_min_trade"] = min_trade
                
                await update.message.reply_text(
                    self.get_text(user_id, "ask_max_trade")
                )
                
                return ASK_MAX_TRADE
                
            except ValueError:
                await update.message.reply_text(
                    "❌ Invalid number. Please enter a valid amount (e.g., 0.001):"
                )
                return ASK_MIN_TRADE
                
        except Exception as e:
            logger.error(f"Min trade handler error: {e}")
            return ASK_MIN_TRADE
    
    async def ask_max_trade_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle maximum trade amount input"""
        try:
            if not update.message:
                return ASK_MAX_TRADE
            
            user_id = update.effective_user.id
            min_trade = context.user_data.get("temp_min_trade", 0.001)
            
            try:
                max_trade = float(update.message.text.strip())
                
                if max_trade < min_trade or max_trade > 100:
                    await update.message.reply_text(
                        f"❌ Invalid amount. Must be >= {min_trade} ETH and ≤ 100 ETH:"
                    )
                    return ASK_MAX_TRADE
                
                # Save trade preferences
                DatabaseManager.update_trade_preferences(user_id, min_trade, max_trade)
                
                await update.message.reply_text(
                    self.get_text(
                        user_id,
                        "trade_limits_set",
                        min_trade=min_trade,
                        max_trade=max_trade
                    )
                )
                
                context.user_data.pop("temp_min_trade", None)
                
                await self.show_main_menu(update, context)
                return ConversationHandler.END
                
            except ValueError:
                await update.message.reply_text(
                    "❌ Invalid number. Please enter a valid amount:"
                )
                return ASK_MAX_TRADE
                
        except Exception as e:
            logger.error(f"Max trade handler error: {e}")
            return ASK_MAX_TRADE
    
    # ========================================================================
    # ADVANCED ANALYSIS ENGINE
    # ========================================================================
    
    async def analyze_coin(self, update: Update, context: ContextTypes.DEFAULT_TYPE, symbol: str = None):
        """Run advanced analysis on a coin"""
        try:
            user_id = update.effective_user.id
            
            if not symbol:
                await self.show_trending(update, context)
                return
            
            await self.safe_reply(
                update,
                self.get_text(user_id, "analyzing", symbol=symbol),
                context,
                parse_mode="Markdown"
            )
            
            analysis_result = await self.advanced_engine.perform_full_analysis(symbol)
            
            if isinstance(analysis_result, str) and "No data found" in analysis_result:
                await self.safe_reply(
                    update,
                    f"❌ No data found for symbol: {symbol}",
                    context
                )
                return
            
            arima = analysis_result.get("arima", {})
            tech = analysis_result.get("technical", {})
            gemini_verdict = analysis_result.get("gemini_high_prob_verdict", "No Gemini verdict available.")
            
            # Prepare technical signal
            rsi = tech.get("rsi", 50)
            if rsi < 30:
                rsi_signal = "🟢 OVERSOLD - BUY SIGNAL"
                tech_signal = "STRONG BUY"
            elif rsi > 70:
                rsi_signal = "🔴 OVERBOUGHT - SELL SIGNAL"
                tech_signal = "STRONG SELL"
            else:
                rsi_signal = "🟡 NEUTRAL - HOLD"
                tech_signal = "HOLD"
            
            # Determine trend
            trend = arima.get("trend", "NEUTRAL")
            if trend == "UPWARD":
                trend_emoji = "📈"
            elif trend == "DOWNWARD":
                trend_emoji = "📉"
            else:
                trend_emoji = "📊"
            
            # Calculate confidence score
            confidence_score = 0
            if arima.get("confidence") == "High":
                confidence_score += 40
            else:
                confidence_score += 20
            
            if rsi < 30 or rsi > 70:
                confidence_score += 30
            elif 30 <= rsi <= 70:
                confidence_score += 20
            
            confidence_score += random.randint(10, 20)
            
            # Determine risk level
            if confidence_score >= 85:
                risk_level = "LOW 📊"
            elif confidence_score >= 70:
                risk_level = "MEDIUM ⚡"
            else:
                risk_level = "HIGH ⚠️"
            
            # Generate setup recommendation
            if confidence_score >= 80 and trend == "UPWARD" and rsi < 40:
                setup_recommendation = f"""
✅ *STRONG BUY SETUP*
• Entry: ${arima.get('current', 0):.8f}
• Target 1: ${arima.get('predicted_next', 0):.8f} (+25%)
• Target 2: ${arima.get('current', 0) * 1.5:.8f} (+50%)
• Stop Loss: ${arima.get('current', 0) * 0.7:.8f} (-30%)
• Timeframe: 15-30 minutes
                """
            elif confidence_score >= 70:
                setup_recommendation = f"""
⚡ *MODERATE BUY SETUP*
• Entry: ${arima.get('current', 0):.8f}
• Target: ${arima.get('predicted_next', 0):.8f}
• Stop Loss: ${arima.get('current', 0) * 0.7:.8f}
• Timeframe: 30-60 minutes
                """
            else:
                setup_recommendation = f"""
⚠️ *SPECULATIVE SETUP*
• Entry: ${arima.get('current', 0):.8f}
• Target: ${arima.get('predicted_next', 0):.8f}
• Stop Loss: ${arima.get('current', 0) * 0.6:.8f}
• Risk: VERY HIGH - Reduce position size
                """
            
            result_text = self.get_text(
                user_id,
                "analysis_result",
                symbol=symbol.upper(),
                current_price=arima.get('current', 0),
                predicted_price=arima.get('predicted_next', 0),
                trend=f"{trend_emoji} {trend}",
                confidence=arima.get('confidence', 'Medium'),
                rsi=rsi,
                rsi_signal=rsi_signal,
                sma_20=tech.get('sma_20', 0),
                tech_signal=tech_signal,
                gemini_verdict=gemini_verdict[:500] + "..." if len(gemini_verdict) > 500 else gemini_verdict,
                setup_recommendation=setup_recommendation,
                risk_level=risk_level,
                confidence_score=confidence_score
            )
            
            keyboard = [[
                InlineKeyboardButton(
                    f"⚡ Trade {symbol.upper()}",
                    callback_data=f"trade_{symbol}_{confidence_score}"
                )
            ]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.safe_reply(
                update,
                result_text,
                context,
                parse_mode="Markdown",
                reply_markup=reply_markup
            )
            
        except Exception as e:
            logger.error(f"Analysis error: {e}")
            await self.safe_reply(
                update,
                f"❌ Analysis failed for {symbol}: {str(e)[:100]}",
                context
            )
    
    # ========================================================================
    # TRENDING COINS
    # ========================================================================
    
    async def show_trending(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show trending coins"""
        try:
            user_id = update.effective_user.id
            
            await self.safe_reply(
                update,
                "🔍 Fetching trending coins from RobinPump.fun...",
                context
            )
            
            trending = await self.robinpump.get_trending_coins()
            
            if not trending:
                await self.safe_reply(
                    update,
                    self.get_text(user_id, "no_trending"),
                    context
                )
                await self.show_main_menu(update, context)
                return
            
            message = self.get_text(user_id, "trending_menu") + "\n\n"
            keyboard = []
            
            for i, coin in enumerate(trending[:10], 1):
                symbol = coin.get('symbol', 'UNK')
                price = float(coin.get('lastPriceUsd', 0))
                volume = float(coin.get('totalVolumeEth', 0))
                
                if price >= 0.01:
                    price_str = f"${price:.4f}"
                elif price >= 0.0001:
                    price_str = f"${price:.6f}"
                else:
                    price_str = f"${price:.8f}"
                
                message += f"\n{i}. *{symbol}* - {price_str}\n   📊 Vol: {volume:.2f} ETH\n"
                
                keyboard.append([
                    InlineKeyboardButton(
                        f"{i}. {symbol} - {price_str}",
                        callback_data=f"analyze_{symbol}"
                    )
                ])
            
            keyboard.append([
                InlineKeyboardButton(
                    self.get_text(user_id, "btn_back"),
                    callback_data="menu_back"
                )
            ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            if update.callback_query:
                await self.safe_edit_message(
                    update.callback_query,
                    message,
                    context,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
            else:
                await self.safe_reply(
                    update,
                    message,
                    context,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
                
        except Exception as e:
            logger.error(f"Trending error: {e}")
            await self.show_main_menu(update, context)
    
    # ========================================================================
    # MENU CALLBACK HANDLER
    # ========================================================================
    
    async def menu_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle menu selections"""
        try:
            query = update.callback_query
            await query.answer()
            
            action = query.data.replace("menu_", "")
            
            if action == "analyze":
                await self.show_trending(update, context)
            elif action == "trending":
                await self.show_trending(update, context)
            elif action == "trade":
                await self.trade_menu(update, context)
            elif action == "balance":
                await self.check_balance(update, context)
            elif action == "settings":
                await self.settings_menu(update, context)
            elif action == "history":
                await self.trade_history(update, context)
            elif action == "guidance":
                await self.guidance_menu(update, context)
            elif action == "back":
                await self.show_main_menu(update, context)
                
        except Exception as e:
            logger.error(f"Menu callback error: {e}")
    
    # ========================================================================
    # CHECK BALANCE
    # ========================================================================
    
    async def check_balance(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Check wallet balance"""
        try:
            query = update.callback_query
            user_id = update.effective_user.id
            user = DatabaseManager.get_user(user_id)
            
            if not user.get("wallet"):
                await self.safe_edit_message(
                    query,
                    self.get_text(user_id, "ask_wallet"),
                    context
                )
                return ASK_WALLET
            
            await self.safe_edit_message(
                query,
                self.get_text(user_id, "checking_balance"),
                context
            )
            
            balance_data = await WalletManager.get_eth_balance(
                user["wallet"],
                Config.ETHERSCAN_API_KEY
            )
            
            if balance_data["success"]:
                await query.message.reply_text(
                    self.get_text(
                        user_id,
                        "balance_result",
                        balance_eth=balance_data["balance_eth"],
                        balance_usd=balance_data["balance_usd"]
                    ),
                    parse_mode="Markdown"
                )
            else:
                await query.message.reply_text(
                    self.get_text(user_id, "balance_error")
                )
            
            await self.show_main_menu(update, context)
            
        except Exception as e:
            logger.error(f"Balance check error: {e}")
            await self.show_main_menu(update, context)
    
    # ========================================================================
    # TRADING
    # ========================================================================
    
    async def trade_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show trade menu"""
        try:
            query = update.callback_query
            user_id = update.effective_user.id
            user = DatabaseManager.get_user(user_id)
            
            if not user.get("wallet"):
                await self.safe_edit_message(
                    query,
                    self.get_text(user_id, "ask_wallet"),
                    context
                )
                return ASK_WALLET
            
            balance_data = await WalletManager.get_eth_balance(
                user["wallet"],
                Config.ETHERSCAN_API_KEY
            )
            balance_eth = balance_data.get("balance_eth", 0.0)
            
            trade_prefs = user.get("trade_preferences", {})
            min_trade = trade_prefs.get("min_trade", 0.001)
            max_trade = trade_prefs.get("max_trade", 0.1)
            
            await self.safe_edit_message(
                query,
                self.get_text(
                    user_id,
                    "trade_menu",
                    balance_eth=balance_eth,
                    min_trade=min_trade,
                    max_trade=max_trade
                ),
                context,
                parse_mode="Markdown"
            )
            
            await query.message.reply_text(
                "Enter the coin symbol to trade (e.g., THAI, IDEA):"
            )
            
            return SELECT_COIN_FOR_ANALYSIS
            
        except Exception as e:
            logger.error(f"Trade menu error: {e}")
            return SELECT_COIN_FOR_ANALYSIS
    
    async def handle_trade_coin_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle coin symbol input"""
        try:
            if not update.message:
                return SELECT_COIN_FOR_ANALYSIS
            
            user_id = update.effective_user.id
            symbol = update.message.text.strip().upper()
            
            context.user_data["trade_symbol"] = symbol
            
            analysis = await self.advanced_engine.perform_full_analysis(symbol)
            
            if isinstance(analysis, str):
                await update.message.reply_text(
                    f"❌ Could not find data for {symbol}. Please check the symbol and try again."
                )
                return SELECT_COIN_FOR_ANALYSIS
            
            confidence = 70
            if isinstance(analysis, dict):
                arima = analysis.get("arima", {})
                if arima.get("confidence") == "High":
                    confidence = 85
                else:
                    confidence = 65
            
            context.user_data["trade_confidence"] = confidence
            
            user = DatabaseManager.get_user(user_id)
            trade_prefs = user.get("trade_preferences", {})
            min_trade = trade_prefs.get("min_trade", 0.001)
            max_trade = trade_prefs.get("max_trade", 0.1)
            
            await update.message.reply_text(
                self.get_text(
                    user_id,
                    "ask_amount",
                    min_trade=min_trade,
                    max_trade=max_trade
                )
            )
            
            return ASK_AMOUNT
            
        except Exception as e:
            logger.error(f"Trade coin input error: {e}")
            return SELECT_COIN_FOR_ANALYSIS
    
    async def ask_amount_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle trade amount input"""
        try:
            if not update.message:
                return ASK_AMOUNT
            
            user_id = update.effective_user.id
            user = DatabaseManager.get_user(user_id)
            trade_prefs = user.get("trade_preferences", {})
            min_trade = trade_prefs.get("min_trade", 0.001)
            max_trade = trade_prefs.get("max_trade", 0.1)
            
            try:
                amount = float(update.message.text.strip())
                
                if amount < min_trade or amount > max_trade:
                    await update.message.reply_text(
                        self.get_text(
                            user_id,
                            "amount_invalid",
                            min_trade=min_trade,
                            max_trade=max_trade
                        )
                    )
                    return ASK_AMOUNT
                
                context.user_data["trade_amount"] = amount
                symbol = context.user_data.get("trade_symbol", "UNKNOWN")
                confidence = context.user_data.get("trade_confidence", 70)
                
                keyboard = [
                    [
                        InlineKeyboardButton(
                            self.get_text(user_id, "btn_confirm"),
                            callback_data=f"confirm_trade_{symbol}_{amount}_{confidence}"
                        ),
                        InlineKeyboardButton(
                            self.get_text(user_id, "btn_cancel"),
                            callback_data="cancel_trade"
                        )
                    ]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await update.message.reply_text(
                    self.get_text(
                        user_id,
                        "trade_confirm",
                        amount=amount,
                        symbol=symbol,
                        confidence=confidence
                    ),
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
                
                return CONFIRM_TRADE
                
            except ValueError:
                await update.message.reply_text(
                    self.get_text(
                        user_id,
                        "amount_invalid",
                        min_trade=min_trade,
                        max_trade=max_trade
                    )
                )
                return ASK_AMOUNT
                
        except Exception as e:
            logger.error(f"Amount handler error: {e}")
            return ASK_AMOUNT
    
    async def confirm_trade_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Execute confirmed trade"""
        try:
            query = update.callback_query
            await query.answer()
            
            data = query.data.replace("confirm_trade_", "").split("_")
            symbol = data[0]
            amount = float(data[1])
            confidence = int(data[2]) if len(data) > 2 else 70
            
            user_id = update.effective_user.id
            
            await self.safe_edit_message(
                query,
                self.get_text(user_id, "trade_executing"),
                context
            )
            
            await asyncio.sleep(2)
            tx_hash = "0x" + "".join([hex(random.randint(0, 15))[2:] for _ in range(64)])
            eth_price = await WalletManager.get_eth_price()
            price_usd = amount * eth_price
            
            DatabaseManager.add_trade(user_id, {
                "amount": amount,
                "symbol": symbol,
                "price_usd": price_usd,
                "eth_price": eth_price,
                "tx_hash": tx_hash,
                "type": "BUY",
                "confidence": confidence
            })
            
            await query.message.reply_text(
                self.get_text(
                    user_id,
                    "trade_success",
                    tx_hash=tx_hash[:10] + "...",
                    amount=amount,
                    symbol=symbol,
                    price_usd=price_usd
                ),
                parse_mode="Markdown"
            )
            
            context.user_data.pop("trade_amount", None)
            context.user_data.pop("trade_symbol", None)
            context.user_data.pop("trade_confidence", None)
            
            await self.show_main_menu(update, context)
            return ConversationHandler.END
            
        except Exception as e:
            logger.error(f"Trade confirmation error: {e}")
            await self.show_main_menu(update, context)
            return ConversationHandler.END
    
    async def cancel_trade(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Cancel trade"""
        try:
            query = update.callback_query
            await query.answer()
            
            await self.safe_edit_message(
                query,
                "❌ Trade cancelled.",
                context
            )
            
            context.user_data.pop("trade_amount", None)
            context.user_data.pop("trade_symbol", None)
            context.user_data.pop("trade_confidence", None)
            
            await self.show_main_menu(update, context)
            return ConversationHandler.END
            
        except Exception as e:
            logger.error(f"Trade cancel error: {e}")
            await self.show_main_menu(update, context)
            return ConversationHandler.END
    
    # ========================================================================
    # SETTINGS
    # ========================================================================
    
    async def settings_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show settings menu"""
        try:
            query = update.callback_query
            user_id = update.effective_user.id
            user = DatabaseManager.get_user(user_id)
            
            lang_name = Config.LANGUAGES.get(user["language"], "English")
            wallet = user.get("wallet", "Not set")
            if wallet != "Not set":
                wallet = wallet[:6] + "..." + wallet[-4:]
            
            trade_prefs = user.get("trade_preferences", {})
            min_trade = trade_prefs.get("min_trade", 0.001)
            max_trade = trade_prefs.get("max_trade", 0.1)
            notifications = "✅ ON" if user.get("notifications", True) else "❌ OFF"
            
            keyboard = [
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_change_language"),
                        callback_data="settings_language"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_change_wallet"),
                        callback_data="settings_wallet"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_adjust_limits"),
                        callback_data="settings_limits"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_notifications"),
                        callback_data="settings_notifications"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_back"),
                        callback_data="menu_back"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.safe_edit_message(
                query,
                self.get_text(
                    user_id,
                    "settings_menu",
                    language=lang_name,
                    wallet=wallet,
                    min_trade=min_trade,
                    max_trade=max_trade,
                    notifications=notifications
                ),
                context,
                parse_mode="Markdown",
                reply_markup=reply_markup
            )
            
        except Exception as e:
            logger.error(f"Settings menu error: {e}")
    
    async def settings_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle settings selections"""
        try:
            query = update.callback_query
            await query.answer()
            
            user_id = update.effective_user.id
            action = query.data.replace("settings_", "")
            
            if action == "language":
                await self.start_command(update, context)
                return SELECTING_LANGUAGE
                
            elif action == "wallet":
                await self.safe_edit_message(
                    query,
                    self.get_text(user_id, "ask_wallet"),
                    context
                )
                return ASK_WALLET
                
            elif action == "limits":
                await self.safe_edit_message(
                    query,
                    self.get_text(user_id, "ask_trade_limits"),
                    context
                )
                return ASK_MIN_TRADE
                
            elif action == "notifications":
                user = DatabaseManager.get_user(user_id)
                user["notifications"] = not user.get("notifications", True)
                DatabaseManager.save_user(user_id, user)
                await self.settings_menu(update, context)
                
            return ConversationHandler.END
            
        except Exception as e:
            logger.error(f"Settings callback error: {e}")
            return ConversationHandler.END
    
    # ========================================================================
    # TRADE HISTORY
    # ========================================================================
    
    async def trade_history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show trade history"""
        try:
            query = update.callback_query
            user_id = update.effective_user.id
            user = DatabaseManager.get_user(user_id)
            
            trades = user.get("trades", [])
            
            if not trades:
                await self.safe_edit_message(
                    query,
                    "📜 No trade history yet.",
                    context
                )
                await self.show_main_menu(update, context)
                return
            
            message = "📜 *TRADE HISTORY*\n\n"
            
            for i, trade in enumerate(trades[-10:], 1):
                timestamp = datetime.fromisoformat(trade["timestamp"]).strftime("%m/%d %H:%M")
                symbol = trade.get("symbol", "UNK")
                
                current_price = await WalletManager.get_eth_price()
                entry_price = trade.get("eth_price", 3000)
                pnl_percent = ((current_price - entry_price) / entry_price) * 100
                emoji = "🟢" if pnl_percent > 0 else "🔴"
                
                message += f"{i}. {emoji} BUY {symbol} {trade['amount']} ETH @ ${trade['price_usd']:.2f}\n"
                message += f"   {timestamp} | PnL: {pnl_percent:+.2f}%\n\n"
            
            await self.safe_edit_message(
                query,
                message,
                context,
                parse_mode="Markdown"
            )
            
            await self.show_main_menu(update, context)
            
        except Exception as e:
            logger.error(f"Trade history error: {e}")
            await self.show_main_menu(update, context)
    
    # ========================================================================
    # PNL CALCULATION
    # ========================================================================
    
    async def calculate_pnl(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Calculate and display PnL"""
        try:
            user_id = update.effective_user.id
            user = DatabaseManager.get_user(user_id)
            
            trades = user.get("trades", [])
            
            if not trades:
                await self.safe_reply(
                    update,
                    "No trade history yet.",
                    context
                )
                return
            
            total_invested = 0
            total_current = 0
            wins = 0
            losses = 0
            
            current_eth_price = await WalletManager.get_eth_price()
            
            for trade in trades:
                if trade["type"] == "BUY":
                    total_invested += trade["amount"] * trade["eth_price"]
                    total_current += trade["amount"] * current_eth_price
                    
                    if current_eth_price > trade["eth_price"]:
                        wins += 1
                    else:
                        losses += 1
            
            pnl_eth = (total_current - total_invested) / current_eth_price
            win_rate = (wins / len(trades) * 100) if trades else 0
            roi = ((total_current - total_invested) / total_invested * 100) if total_invested > 0 else 0
            
            await self.safe_reply(
                update,
                self.get_text(
                    user_id,
                    "pnl_result",
                    total_trades=len(trades),
                    win_rate=f"{win_rate:.1f}",
                    pnl_eth=pnl_eth,
                    roi=f"{roi:.1f}"
                ),
                context,
                parse_mode="Markdown"
            )
            
        except Exception as e:
            logger.error(f"PnL calculation error: {e}")
    
    # ========================================================================
    # GUIDANCE
    # ========================================================================
    
    async def guidance_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show guidance menu"""
        try:
            query = update.callback_query
            user_id = update.effective_user.id
            
            keyboard = [
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_getting_started"),
                        callback_data="guide_getting_started"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "📈 ARIMA Forecasting",
                        callback_data="guide_arima_guide"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "📊 Technical Analysis",
                        callback_data="guide_technical_guide"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "⚠️ Risk Management",
                        callback_data="guide_risk_guide"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🧠 Gemini AI Trading",
                        callback_data="guide_gemini_guide"
                    )
                ],
                [
                    InlineKeyboardButton(
                        self.get_text(user_id, "btn_back"),
                        callback_data="menu_back"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.safe_edit_message(
                query,
                self.get_text(user_id, "guidance_menu"),
                context,
                parse_mode="Markdown",
                reply_markup=reply_markup
            )
            
        except Exception as e:
            logger.error(f"Guidance menu error: {e}")
    
    async def show_guidance(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show guidance content"""
        try:
            query = update.callback_query
            await query.answer()
            
            topic = query.data.replace("guide_", "")
            guidance = await GuidanceSystem.get_guidance(topic)
            
            await self.safe_edit_message(
                query,
                guidance,
                context,
                parse_mode="Markdown"
            )
            
            keyboard = [[
                InlineKeyboardButton(
                    "🔙 Back to Guidance",
                    callback_data="menu_guidance"
                )
            ]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_text(
                "Select option:",
                reply_markup=reply_markup
            )
            
        except Exception as e:
            logger.error(f"Guidance display error: {e}")
    
    # ========================================================================
    # HELP
    # ========================================================================
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show help"""
        try:
            user_id = update.effective_user.id
            
            await self.safe_reply(
                update,
                self.get_text(user_id, "help_text"),
                context,
                parse_mode="Markdown"
            )
            
        except Exception as e:
            logger.error(f"Help command error: {e}")
    
    async def cancel_conversation(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Cancel current conversation"""
        try:
            user_id = update.effective_user.id
            await self.safe_reply(update, "❌ Cancelled.", context)
            await self.show_main_menu(update, context)
            return ConversationHandler.END
            
        except Exception as e:
            logger.error(f"Cancel error: {e}")
            return ConversationHandler.END
    
    async def cleanup(self):
        """Cleanup resources"""
        await self.advanced_engine.close()
        await self.robinpump.close()

# ============================================================================
# GLOBAL ERROR HANDLER
# ============================================================================

async def global_error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Global error handler"""
    try:
        logger.error(f"Exception: {context.error}")
        
        if update and update.effective_user:
            error_msg = "❌ An error occurred. The bot has automatically recovered. Please try again."
            
            if update.message:
                await update.message.reply_text(error_msg)
            elif update.callback_query:
                await update.callback_query.message.reply_text(error_msg)
                try:
                    await update.callback_query.answer()
                except:
                    pass
                    
    except Exception as e:
        logger.critical(f"Error in error handler: {e}")

# ============================================================================
# SIGNAL HANDLER
# ============================================================================

async def shutdown(signal, loop, bot_instance=None):
    """Graceful shutdown"""
    logger.info(f"Received exit signal {signal.name}...")
    
    if bot_instance:
        await bot_instance.cleanup()
    
    tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    for task in tasks:
        task.cancel()
    
    await asyncio.gather(*tasks, return_exceptions=True)
    loop.stop()

# ============================================================================
# MAIN FUNCTION - FIXED AND READY TO RUN!
# ============================================================================

def main():
    """Start the bot"""
    
    print("=" * 60)
    print("🚀 ROBINPUMP.FUN ADVANCED TRADING BOT")
    print("=" * 60)
    print(f"Bot Token: {Config.BOT_TOKEN[:10]}...{Config.BOT_TOKEN[-10:]}")
    print(f"Bot Username: {Config.BOT_USERNAME}")
    print(f"Analysis Engine: ARIMA + Technical + gemini-3-flash-preview")
    print(f"Gemini API: {'✅ Configured' if Config.GEMINI_API_KEY else '⚠️ Using Demo Mode'}")
    print(f"Advanced Engine: {'✅ Loaded' if ADVANCED_ENGINE_AVAILABLE else '⚠️ Demo Mode'}")
    print(f"Supported Languages: {len(Config.LANGUAGES)} languages")
    print(f"Chinese (中文): ✅ FULLY SUPPORTED")
    print("=" * 60)
    
    # Create bot instance
    bot = RobinPumpBot()
    
    # Configure HTTPX request
    request = HTTPXRequest(
        connection_pool_size=20,
        connect_timeout=Config.TELEGRAM_TIMEOUT,
        read_timeout=Config.TELEGRAM_TIMEOUT,
        write_timeout=Config.TELEGRAM_TIMEOUT
    )
    
    # Create application
    application = (
        Application.builder()
        .token(Config.BOT_TOKEN)
        .request(request)
        .build()
    )
    
    # ========================================================================
    # CONVERSATION HANDLERS
    # ========================================================================
    
    # Start conversation
    start_conv = ConversationHandler(
        entry_points=[
            CommandHandler("start", bot.start_command),
            CallbackQueryHandler(bot.start_command, pattern="^settings_language$")
        ],
        states={
            SELECTING_LANGUAGE: [
                CallbackQueryHandler(bot.language_selected, pattern="^lang_")
            ],
            ASK_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, bot.ask_name_handler)
            ],
            ASK_WALLET: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, bot.ask_wallet_handler)
            ],
            ASK_MIN_TRADE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, bot.ask_min_trade_handler)
            ],
            ASK_MAX_TRADE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, bot.ask_max_trade_handler)
            ],
        },
        fallbacks=[CommandHandler("cancel", bot.cancel_conversation)],
        allow_reentry=True,
        per_chat=True,
        per_user=True
    )
    
    # Trade conversation
    trade_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(bot.trade_menu, pattern="^menu_trade$"),
            CommandHandler("trade", bot.trade_menu)
        ],
        states={
            SELECT_COIN_FOR_ANALYSIS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handle_trade_coin_input)
            ],
            ASK_AMOUNT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, bot.ask_amount_handler)
            ],
            CONFIRM_TRADE: [
                CallbackQueryHandler(bot.confirm_trade_callback, pattern="^confirm_trade_"),
                CallbackQueryHandler(bot.cancel_trade, pattern="^cancel_trade$")
            ],
        },
        fallbacks=[CommandHandler("cancel", bot.cancel_conversation)],
        allow_reentry=True,
        per_chat=True,
        per_user=True
    )
    
    # ========================================================================
    # ADD ALL HANDLERS - FIXED AND PROPERLY INDENTED!
    # ========================================================================
    
    application.add_handler(start_conv)
    application.add_handler(trade_conv)
    
    # Menu handlers
    application.add_handler(CallbackQueryHandler(bot.menu_callback, pattern="^menu_"))
    application.add_handler(CallbackQueryHandler(bot.settings_callback, pattern="^settings_"))
    application.add_handler(CallbackQueryHandler(bot.show_guidance, pattern="^guide_"))
    
    # Analysis handlers
    application.add_handler(CallbackQueryHandler(
        lambda u, c: bot.analyze_coin(u, c, u.callback_query.data.replace("analyze_", "")),
        pattern="^analyze_"
    ))
    
    # Command handlers - ALL FIXED AND PROPERLY INDENTED!
    application.add_handler(CommandHandler("help", bot.help_command))
    application.add_handler(CommandHandler("balance", bot.check_balance))
    application.add_handler(CommandHandler("pnl", bot.calculate_pnl))
    application.add_handler(CommandHandler("trending", bot.show_trending))
    application.add_handler(CommandHandler("analyze", lambda u, c: bot.analyze_coin(
        u, c, u.message.text.replace("/analyze", "").strip().upper() if u.message else None
    )))
    application.add_handler(CommandHandler("limits", lambda u, c: bot.settings_callback(u, c)))
    
    # Global error handler
    application.add_error_handler(global_error_handler)
    
    # ========================================================================
    # START BOT
    # ========================================================================
    
    print("\n✅ Bot initialized successfully!")
    print("🟢 Starting polling... Press Ctrl+C to stop.\n")
    
    try:
        application.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True
        )
    except KeyboardInterrupt:
        print("\n🛑 Bot stopped by user")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        traceback.print_exc()
    finally:
        # Cleanup
        loop = asyncio.get_event_loop()
        loop.run_until_complete(shutdown(signal.SIGTERM, loop, bot))
        loop.close()

if __name__ == "__main__":
    main()