# wallet.py
import requests
from typing import Optional, Dict
import time

def get_eth_balance_v2(
    address: str,
    api_key: str,
    chain_id: int = 1
) -> Optional[Dict]:
    """
    Etherscan API V2 - Returns native token balance
    """
    url = "https://api.etherscan.io/v2/api"
    
    params = {
        "module": "account",
        "action": "balance",
        "address": address,
        "chainid": chain_id,
        "tag": "latest",
        "apikey": api_key
    }
    
    try:
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
        
        if data.get("status") != "1":
            return {
                "success": False,
                "error": data.get("message", "Unknown error"),
                "balance_eth": 0.0,
                "balance_usd": 0.0
            }
        
        balance_wei = int(data["result"])
        balance_eth = balance_wei / 10**18
        
        # Get ETH price in USD
        eth_price = get_eth_price()
        balance_usd = balance_eth * eth_price
        
        return {
            "success": True,
            "balance_eth": balance_eth,
            "balance_usd": balance_usd,
            "balance_wei": balance_wei,
            "address": address,
            "chain_id": chain_id
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "balance_eth": 0.0,
            "balance_usd": 0.0
        }

def get_eth_price() -> float:
    """Get current ETH price in USD"""
    try:
        # Using CoinGecko free API
        url = "https://api.coingecko.com/api/v3/simple/price?ids=ethereum&vs_currencies=usd"
        r = requests.get(url, timeout=10)
        data = r.json()
        return data.get("ethereum", {}).get("usd", 3200.0)
    except:
        # Fallback price
        return 3200.0

def validate_eth_address(address: str) -> bool:
    """Basic Ethereum address validation"""
    if not address:
        return False
    if not address.startswith("0x"):
        return False
    if len(address) != 42:
        return False
    # Check if it's hex
    try:
        int(address[2:], 16)
        return True
    except:
        return False