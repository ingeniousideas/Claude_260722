"""
models.py

SQLModel table definitions (persistence layer) and Pydantic response
schemas (API contract layer) for the TradeStream PoC.
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel
from sqlmodel import Field, SQLModel

# ---------------------------------------------------------------------------
# SQLModel tables
# ---------------------------------------------------------------------------


class Asset(SQLModel, table=True):
    """A tradable instrument known to the platform."""

    ticker: str = Field(primary_key=True)
    name: str


class PortfolioHolding(SQLModel, table=True):
    """Association between a portfolio and a ticker it holds."""

    id: Optional[int] = Field(default=None, primary_key=True)
    portfolio_id: str = Field(index=True, default="default-portfolio")
    ticker: str = Field(index=True, foreign_key="asset.ticker")


class SectorGroupMembership(SQLModel, table=True):
    """Maps a ticker to a custom sector/group with a weighting."""

    id: Optional[int] = Field(default=None, primary_key=True)
    group_id: str = Field(index=True)
    ticker: str = Field(index=True, foreign_key="asset.ticker")
    weight_percentage: float


class PriceCacheEntry(SQLModel, table=True):
    """
    Locally cached price/performance data for a given ticker + timeframe.
    Presence of a row here means the data can be served from cache;
    absence means the service layer must fall back to the external
    market data provider.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    ticker: str = Field(index=True)
    timeframe: str = Field(index=True)
    period_start_price: float
    current_price: float
    last_updated: datetime


# ---------------------------------------------------------------------------
# Pydantic response schemas
# ---------------------------------------------------------------------------


class TickerListResponse(BaseModel):
    portfolioId: str
    tickers: List[str]
    totalAssetsCount: int


class AssetPerformanceResponse(BaseModel):
    ticker: str
    requestedTimeframe: str
    periodStartPrice: float
    currentPrice: float
    periodPriceChange: float
    periodPricePercentChange: float
    lastUpdated: str
    dataSource: str


class GroupAssetPerformance(BaseModel):
    ticker: str
    weightPercentage: float
    periodPricePercentChange: float
    contributionToGroupChange: float


class CacheStatusSummary(BaseModel):
    totalRequested: int
    cacheHits: int
    externalFetches: int


class GroupPerformanceResponse(BaseModel):
    groupId: str
    requestedTimeframe: str
    groupPeriodPercentChange: float
    totalAssetsCount: int
    assets: List[GroupAssetPerformance]
    cacheStatusSummary: CacheStatusSummary
