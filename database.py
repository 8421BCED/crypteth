# database.py
import json
import os
from typing import Dict, Optional
from datetime import datetime

DB_FILE = "user_data.json"

def init_db():
    """Initialize database file"""
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w") as f:
            json.dump({}, f)

def get_user(user_id: int) -> Dict:
    """Get user data"""
    init_db()
    with open(DB_FILE, "r") as f:
        data = json.load(f)
    
    user_id = str(user_id)
    if user_id not in data:
        data[user_id] = {
            "user_id": user_id,
            "name": None,
            "language": "en",
            "wallet": None,
            "created_at": datetime.now().isoformat(),
            "trades": [],
            "balance_history": [],
            "notifications": True
        }
        save_db(data)
    
    return data[user_id]

def save_user(user_id: int, user_data: Dict):
    """Save user data"""
    init_db()
    with open(DB_FILE, "r") as f:
        data = json.load(f)
    
    data[str(user_id)] = user_data
    
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=2)

def save_db(data: Dict):
    """Save entire database"""
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=2)

def add_trade(user_id: int, trade_data: Dict):
    """Add trade to history"""
    user = get_user(user_id)
    
    if "trades" not in user:
        user["trades"] = []
    
    trade_data["timestamp"] = datetime.now().isoformat()
    user["trades"].append(trade_data)
    
    # Keep last 100 trades
    if len(user["trades"]) > 100:
        user["trades"] = user["trades"][-100:]
    
    save_user(user_id, user)