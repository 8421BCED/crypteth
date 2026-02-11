# config.py
import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot
BOT_TOKEN = "8104776063:AAHumM1iN3HsRG-qpxN-iaPpvByNcp4w_Iw"
BOT_USERNAME = "@P0531d0nBot"

# Etherscan API
ETHERSCAN_API_KEY = "IKAJXR96PCCANB1PP8B3NXNNS2CP3QIQNE"

# OpenRouter API for AI analysis
OPENROUTER_API_KEY = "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"  # You said you have this!

# RobinPump.fun API (from our previous discovery)
ROBINPUMP_API = "https://api.goldsky.com/api/public/project_cmjjrebt3mxpt01rm9yi04vqq/subgraphs/pump-charts/v2/gn"

# Trading settings
MIN_TRADE_AMOUNT = 0.001  # ETH
MAX_TRADE_AMOUNT = 1.0    # ETH

# Chain IDs
# Import our modules
import config
from languages import get_text, TRANSLATIONS
from wallet import get_eth_balance_v2, validate_eth_address, get_eth_price
from analysis import AIAnalyzer
import database as db

# ============================================================================
# CONFIGURATION
# ============================================================================

# Enable logging
CHAIN_IDS = {
    "ethereum": 1,
    "base": 8453,
    "arbitrum": 42161,
    "optimism": 10,
    "polygon": 137
}

# Supported languages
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