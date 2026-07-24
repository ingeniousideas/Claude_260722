"""
services.py

Business logic, cache-check/fallback orchestration, and aggregation
calculations. Routes stay thin and delegate here via FastAPI's
`Depends`, keeping request handling separate from domain logic.
"""
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from fastapi import Depends, HTTPException, status
from sqlmodel import Session, select

from database import get_session
from external_client import ExternalMarketDataClient, ExternalMarketDataError
from models import (
    AssetPerformanceResponse,
    CacheStatusSummary,
    GroupAssetPerformance,
    GroupPerformanceResponse,
    PortfolioHolding,
    PriceCacheEntry,
    SectorGroupMembership,
    TickerListResponse,
)

VALID_TIMEFRAMES = {"1day", "1week", "1month", "1year"}


def validate_timeframe(timeframe: str) -> None:
    """Raise 422 if the requested timeframe isn't one we support."""
    if timeframe not in VALID_TIMEFRAMES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Invalid timeframe '{timeframe}'. "
                f"Must be one of {sorted(VALID_TIMEFRAMES)}."
            ),
        )


class PortfolioService:
    """Handles portfolio-level queries (currently: ticker listing)."""

    def __init__(self, session: Session = Depends(get_session)):
        self.session = session

    def list_tickers(self, portfolio_id: str = "default-portfolio") -> TickerListResponse:
        statement = select(PortfolioHolding.ticker).where(
            PortfolioHolding.portfolio_id == portfolio_id
        )
        tickers = sorted(set(self.session.exec(statement).all()))
        return TickerListResponse(
            portfolioId=portfolio_id,
            tickers=tickers,
            totalAssetsCount=len(tickers),
        )


class MarketDataService:
    """
    Owns the cache-first / external-fallback strategy for individual
    ticker price/performance data, and the data-provenance tagging
    required for audit purposes.
    """

    def __init__(self, session: Session = Depends(get_session)):
        self.session = session
        self.external_client = ExternalMarketDataClient()

    def _get_cached_entry(self, ticker: str, timeframe: str) -> Optional[PriceCacheEntry]:
        statement = select(PriceCacheEntry).where(
            PriceCacheEntry.ticker == ticker,
            PriceCacheEntry.timeframe == timeframe,
        )
        return self.session.exec(statement).first()

    def _persist_cache_entry(
        self,
        ticker: str,
        timeframe: str,
        period_start_price: float,
        current_price: float,
        last_updated: datetime,
    ) -> PriceCacheEntry:
        entry = PriceCacheEntry(
            ticker=ticker,
            timeframe=timeframe,
            period_start_price=period_start_price,
            current_price=current_price,
            last_updated=last_updated,
        )
        self.session.add(entry)
        self.session.commit()
        self.session.refresh(entry)
        return entry

    def get_asset_performance(
        self, ticker: str, timeframe: str
    ) -> Tuple[AssetPerformanceResponse, bool]:
        """
        Returns (response, was_cache_hit).

        Cache-first strategy:
          1. Check local SQLite cache for this (ticker, timeframe).
          2. On miss, call the simulated external provider.
          3. Persist the fetched result back to SQLite.
          4. Tag the response with its data provenance for audit purposes.
        """
        validate_timeframe(timeframe)
        ticker = ticker.upper()

        cached = self._get_cached_entry(ticker, timeframe)
        if cached is not None:
            return self._build_response(cached, source="cache"), True

        try:
            fetched = self.external_client.fetch_price_data(ticker, timeframe)
        except ExternalMarketDataError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"External market data provider unavailable: {exc}",
            )

        if fetched is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    f"Ticker '{ticker}' was not found in local storage "
                    f"or via the external market data provider."
                ),
            )

        entry = self._persist_cache_entry(
            ticker=ticker,
            timeframe=timeframe,
            period_start_price=fetched["periodStartPrice"],
            current_price=fetched["currentPrice"],
            last_updated=fetched["lastUpdated"],
        )
        return self._build_response(entry, source="external_fallback"), False

    @staticmethod
    def _build_response(entry: PriceCacheEntry, source: str) -> AssetPerformanceResponse:
        price_change = round(entry.current_price - entry.period_start_price, 4)
        percent_change = (
            round((price_change / entry.period_start_price) * 100, 4)
            if entry.period_start_price
            else 0.0
        )

        last_updated = entry.last_updated
        if last_updated.tzinfo is None:
            last_updated = last_updated.replace(tzinfo=timezone.utc)

        return AssetPerformanceResponse(
            ticker=entry.ticker,
            requestedTimeframe=entry.timeframe,
            periodStartPrice=entry.period_start_price,
            currentPrice=entry.current_price,
            periodPriceChange=price_change,
            periodPricePercentChange=percent_change,
            lastUpdated=last_updated.isoformat().replace("+00:00", "Z"),
            dataSource=source,
        )


class SectorGroupService:
    """
    Handles sector/custom-group aggregation: pulls per-ticker
    performance (via MarketDataService) and combines it into a
    weighted group figure, plus a cache/external summary for audit.
    """

    def __init__(self, session: Session = Depends(get_session)):
        self.session = session
        self.market_data_service = MarketDataService(session)

    def _get_group_memberships(self, group_id: str) -> List[SectorGroupMembership]:
        statement = select(SectorGroupMembership).where(
            SectorGroupMembership.group_id == group_id
        )
        return list(self.session.exec(statement).all())

    def get_group_performance(
        self, group_id: str, timeframe: str
    ) -> GroupPerformanceResponse:
        validate_timeframe(timeframe)

        memberships = self._get_group_memberships(group_id)
        if not memberships:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Sector group '{group_id}' does not exist.",
            )

        assets: List[GroupAssetPerformance] = []
        cache_hits = 0
        external_fetches = 0
        weighted_group_change = 0.0

        for membership in memberships:
            performance, was_cache_hit = self.market_data_service.get_asset_performance(
                membership.ticker, timeframe
            )
            if was_cache_hit:
                cache_hits += 1
            else:
                external_fetches += 1

            contribution = round(
                performance.periodPricePercentChange * (membership.weight_percentage / 100),
                4,
            )
            weighted_group_change += contribution

            assets.append(
                GroupAssetPerformance(
                    ticker=membership.ticker,
                    weightPercentage=membership.weight_percentage,
                    periodPricePercentChange=performance.periodPricePercentChange,
                    contributionToGroupChange=contribution,
                )
            )

        return GroupPerformanceResponse(
            groupId=group_id,
            requestedTimeframe=timeframe,
            groupPeriodPercentChange=round(weighted_group_change, 4),
            totalAssetsCount=len(assets),
            assets=assets,
            cacheStatusSummary=CacheStatusSummary(
                totalRequested=len(assets),
                cacheHits=cache_hits,
                externalFetches=external_fetches,
            ),
        )
