# config.py
import os
from dotenv import load_dotenv

load_dotenv()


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
#i am daniel nice to meet you 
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