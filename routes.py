"""
routes.py

Thin FastAPI route definitions. All business logic, caching, and
aggregation is delegated to the service layer via `Depends`.
"""
from fastapi import APIRouter, Depends, Query

from models import (
    AssetPerformanceResponse,
    GroupPerformanceResponse,
    TickerListResponse,
)
from services import MarketDataService, PortfolioService, SectorGroupService

router = APIRouter(prefix="/v1")


@router.get(
    "/portfolio/tickers",
    response_model=TickerListResponse,
    summary="List all unique tickers tracked in the customer's portfolio",
)
def get_portfolio_tickers(
    portfolio_service: PortfolioService = Depends(PortfolioService),
) -> TickerListResponse:
    return portfolio_service.list_tickers()


@router.get(
    "/assets/{ticker}/performance",
    response_model=AssetPerformanceResponse,
    summary="Get price/performance data for a single ticker over a timeframe",
)
def get_asset_performance(
    ticker: str,
    timeframe: str = Query(
        ..., description="One of: 1day, 1week, 1month, 1year"
    ),
    market_data_service: MarketDataService = Depends(MarketDataService),
) -> AssetPerformanceResponse:
    performance, _was_cache_hit = market_data_service.get_asset_performance(
        ticker, timeframe
    )
    return performance


@router.get(
    "/assets/groups/{groupId}/performance",
    response_model=GroupPerformanceResponse,
    summary="Get weighted performance for a custom sector/group",
)
def get_group_performance(
    groupId: str,
    timeframe: str = Query(
        ..., description="One of: 1day, 1week, 1month, 1year"
    ),
    sector_group_service: SectorGroupService = Depends(SectorGroupService),
) -> GroupPerformanceResponse:
    return sector_group_service.get_group_performance(groupId, timeframe)
