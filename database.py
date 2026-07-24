"""
database.py

In-memory SQLite engine, session dependency, and startup seeding for
the TradeStream PoC. Uses SQLAlchemy's StaticPool so the single
in-memory database is shared across requests/threads for the lifetime
of the process (a plain in-memory SQLite DB is otherwise scoped to a
single connection).
"""
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from models import Asset, PortfolioHolding, SectorGroupMembership

DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def init_db() -> None:
    """Create tables and seed baseline PoC data. Called on app startup."""
    SQLModel.metadata.create_all(engine)
    _seed_data()


def get_session():
    """FastAPI dependency that yields a DB session per request."""
    with Session(engine) as session:
        yield session


def _seed_data() -> None:
    """
    Seed dummy portfolio assets and sector group mappings so the PoC is
    usable immediately on startup, with no manual setup required.
    """
    with Session(engine) as session:
        # Skip seeding if already populated (defensive, in case init_db
        # is ever called more than once against the same engine).
        if session.get(Asset, "AAPL") is not None:
            return

        assets = [
            Asset(ticker="AAPL", name="Apple Inc."),
            Asset(ticker="MSFT", name="Microsoft Corporation"),
            Asset(ticker="TSLA", name="Tesla, Inc."),
        ]
        session.add_all(assets)

        holdings = [
            PortfolioHolding(portfolio_id="default-portfolio", ticker="AAPL"),
            PortfolioHolding(portfolio_id="default-portfolio", ticker="MSFT"),
            PortfolioHolding(portfolio_id="default-portfolio", ticker="TSLA"),
        ]
        session.add_all(holdings)

        memberships = [
            SectorGroupMembership(
                group_id="tech-sector", ticker="AAPL", weight_percentage=60.0
            ),
            SectorGroupMembership(
                group_id="tech-sector", ticker="MSFT", weight_percentage=40.0
            ),
        ]
        session.add_all(memberships)

        session.commit()
