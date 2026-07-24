"""
external_client.py

Simulated third-party market data client, standing in for a real
integration such as yfinance or Alpha Vantage. Kept deliberately
self-contained (no real network calls) so the PoC runs offline and
deterministically for a given ticker/timeframe, while still modelling
the failure modes a real integration needs to handle:

- Unknown ticker (provider has no data)          -> returns None
- Transient provider failure/timeout              -> raises ExternalMarketDataError
"""
import random
from datetime import datetime, timezone
from typing import Dict, Optional


class ExternalMarketDataError(Exception):
    """Raised when the simulated external market data provider fails or times out."""


class ExternalMarketDataClient:
    """A stand-in for a real market data provider integration."""

    # Baseline "current" prices for tickers the simulated provider knows about.
    _BASE_PRICES: Dict[str, float] = {
        "AAPL": 182.50,
        "MSFT": 415.20,
        "TSLA": 245.10,
    }

    # Rough magnitude of price movement expected over each timeframe,
    # used only to make simulated data look plausible.
    _TIMEFRAME_DRIFT: Dict[str, float] = {
        "1day": 0.004,
        "1week": 0.015,
        "1month": 0.04,
        "1year": 0.18,
    }

    # Simulated failure rate, representing upstream flakiness/timeouts.
    _FAILURE_RATE = 0.03

    def fetch_price_data(self, ticker: str, timeframe: str) -> Optional[Dict]:
        """
        Simulates fetching period-start and current price data for a
        ticker over a given timeframe.

        Returns:
            dict with periodStartPrice, currentPrice, lastUpdated if the
            ticker is known to the provider.
            None if the ticker is unknown to the provider (caller should
            treat this as "not found").

        Raises:
            ExternalMarketDataError if the simulated call fails/times out.
        """
        ticker = ticker.upper()

        if random.random() < self._FAILURE_RATE:
            raise ExternalMarketDataError(
                f"Timed out contacting external market data provider for {ticker}"
            )

        base_price = self._BASE_PRICES.get(ticker)
        if base_price is None:
            return None

        drift = self._TIMEFRAME_DRIFT.get(timeframe, 0.04)

        # Deterministic per (ticker, timeframe) so repeated PoC demos are
        # stable, while still varying by ticker/timeframe.
        rng = random.Random(f"{ticker}-{timeframe}")
        direction = rng.choice([-1, 1])
        pct_move = direction * rng.uniform(0.2, 1.0) * drift

        current_price = round(base_price, 2)
        period_start_price = round(current_price / (1 + pct_move), 2)

        return {
            "periodStartPrice": period_start_price,
            "currentPrice": current_price,
            "lastUpdated": datetime.now(timezone.utc),
        }
