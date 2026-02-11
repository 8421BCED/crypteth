# advanced_analysis.py
import numpy as np
import pandas as pd
import requests
from statsmodels.tsa.arima.model import ARIMA
from typing import Dict, List, Optional
# from google import genai
from datetime import datetime
from google import genai


# Import existing configurations from your bot
from config import OPENROUTER_API_KEY, ROBINPUMP_API

class AdvancedTradingEngine:
    def __init__(self, gemini_api_key: str):
        self.gemini_client = genai.Client(api_key=gemini_api_key)
        self.gemini_model = "gemini-3-flash-preview"
        
        self.robinpump_url = ROBINPUMP_API
        self.headers = {
            "Content-Type": "application/json",
            "Origin": "https://robinpump.fun"
        }

    async def get_market_data(self, symbol: str) -> pd.DataFrame:
        """Fetches historical price data from RobinPump for ARIMA and Technical Analysis."""
        query = """
        query GetCoinHistory($symbol: String!) {
          trades(first: 100, where: {curve_: {symbol: $symbol}}, orderBy: timestamp, orderDirection: desc) {
            priceUsd
            timestamp
          }
        }
        """
        response = requests.post(
            self.robinpump_url,
            json={"query": query, "variables": {"symbol": symbol}},
            timeout=20
        )
        response.raise_for_status()
        data = response.json().get('data', {}).get('trades', [])

        if not data:
            return pd.DataFrame(columns=["priceUsd", "timestamp"])

        df = pd.DataFrame(data)
        df['priceUsd'] = df['priceUsd'].astype(float)
        df['timestamp'] = pd.to_datetime(df['timestamp'].astype(int), unit='s')
        return df.sort_values('timestamp')

    def run_arima_forecast(self, df: pd.DataFrame, steps: int = 5) -> Dict:
        """
        Time Series Analysis (ARIMA):
        Learns from historical price data to predict the next 'n' price steps.
        """
        prices = df['priceUsd'].values
        try:
            # ARIMA(p,d,q) - (5,1,0) is a standard starting point for crypto volatility
            model = ARIMA(prices, order=(5, 1, 0))
            model_fit = model.fit()
            forecast = model_fit.forecast(steps=steps)
            
            trend = "UPWARD" if forecast[-1] > prices[-1] else "DOWNWARD"
            return {
                "current": prices[-1],
                "predicted_next": forecast[-1],
                "trend": trend,
                "confidence": "High" if len(prices) > 50 else "Low"
            }
        except Exception as e:
            return {"error": str(e)}

    def run_technical_indicators(self, df: pd.DataFrame) -> Dict:
        """
        Technical Analysis:
        Calculates RSI and Moving Averages for entry/exit signals.
        """
        prices = df['priceUsd']
        # Simple Moving Average
        sma_20 = prices.rolling(window=20).mean().iloc[-1]
        
        # RSI Calculation
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs.iloc[-1]))

        signal = "BUY" if rsi < 30 else "SELL" if rsi > 70 else "HOLD"
        return {"rsi": rsi, "sma_20": sma_20, "signal": signal}

    async def get_gemini_sentiment(self, symbol: str, tech_data: Dict, arima_data: Dict) -> str:
        """
        Gemini 1.5 Flash Preview:
        Processes real-time tech/market data + social context to give a final verdict.
        """
        prompt = f"""
        Act as a high-frequency crypto trader. Analyze this live data for ${symbol}:
        - Technical Indicator (RSI): {tech_data.get('rsi')}
        - ARIMA Price Forecast: Current {arima_data.get('current')} -> Predicted {arima_data.get('predicted_next')}
        - Market Trend: {arima_data.get('trend')}

        Cross-reference with real-time social media 'hype' patterns. 
        Provide a 3-sentence 'High-Probability Setup' including Entry, Target, and Risk.
        """
        response = self.gemini_client.models.generate_content(
            model=self.gemini_model,
            contents=prompt
        )
        return response.text or "No Gemini response returned."

    async def perform_full_analysis(self, symbol: str):
        """Executive method to run the companion analysis."""
        df = await self.get_market_data(symbol)
        if df.empty: return "No data found."

        arima = self.run_arima_forecast(df)
        tech = self.run_technical_indicators(df)
        gemini_verdict = await self.get_gemini_sentiment(symbol, tech, arima)

        return {
            "symbol": symbol,
            "arima": arima,
            "technical": tech,
            "gemini_high_prob_verdict": gemini_verdict
        }
