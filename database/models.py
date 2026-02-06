"""SQLAlchemy ORM 数据模型"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, BigInteger, Float, String, Boolean, Text, DateTime,
    UniqueConstraint, Index
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# ─────────────────────── 交易对 ───────────────────────
class Symbol(Base):
    __tablename__ = "symbols"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    base_asset = Column(String(10))
    quote_asset = Column(String(10))
    status = Column(String(20), default="TRADING")
    is_tracked = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id, "symbol": self.symbol,
            "base_asset": self.base_asset, "quote_asset": self.quote_asset,
            "status": self.status, "is_tracked": self.is_tracked,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ─────────────────────── K线 (OHLCV) ───────────────────────
class Kline(Base):
    __tablename__ = "klines"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    interval = Column(String(5), nullable=False)
    open_time = Column(BigInteger, nullable=False)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(Float)
    close_time = Column(BigInteger)
    quote_volume = Column(Float)
    trades_count = Column(Integer)
    taker_buy_base_vol = Column(Float)
    taker_buy_quote_vol = Column(Float)

    __table_args__ = (
        UniqueConstraint("symbol", "interval", "open_time", name="uq_kline"),
        Index("ix_kline_lookup", "symbol", "interval", "open_time"),
    )

    def to_dict(self):
        return {
            "open_time": self.open_time,
            "open": self.open, "high": self.high,
            "low": self.low, "close": self.close,
            "volume": self.volume,
            "close_time": self.close_time,
            "quote_volume": self.quote_volume,
            "trades_count": self.trades_count,
        }


# ─────────────────── 逐笔归集成交 ───────────────────
class AggTrade(Base):
    __tablename__ = "agg_trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    agg_trade_id = Column(BigInteger, nullable=False)
    price = Column(Float)
    quantity = Column(Float)
    first_trade_id = Column(BigInteger)
    last_trade_id = Column(BigInteger)
    timestamp = Column(BigInteger, nullable=False)
    is_buyer_maker = Column(Boolean)

    __table_args__ = (
        UniqueConstraint("symbol", "agg_trade_id", name="uq_agg_trade"),
        Index("ix_agg_trade_lookup", "symbol", "timestamp"),
    )

    def to_dict(self):
        return {
            "agg_trade_id": self.agg_trade_id,
            "price": self.price, "quantity": self.quantity,
            "first_trade_id": self.first_trade_id,
            "last_trade_id": self.last_trade_id,
            "timestamp": self.timestamp,
            "is_buyer_maker": self.is_buyer_maker,
        }


# ──────────────────── 深度快照 ────────────────────
class DepthSnapshot(Base):
    __tablename__ = "depth_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    timestamp = Column(BigInteger, nullable=False)
    last_update_id = Column(BigInteger)
    bids = Column(Text)   # JSON 字符串
    asks = Column(Text)   # JSON 字符串

    __table_args__ = (
        Index("ix_depth_lookup", "symbol", "timestamp"),
    )

    def to_dict(self):
        import json
        return {
            "symbol": self.symbol,
            "timestamp": self.timestamp,
            "last_update_id": self.last_update_id,
            "bids": json.loads(self.bids) if self.bids else [],
            "asks": json.loads(self.asks) if self.asks else [],
        }


# ──────────────────── 24h行情 ────────────────────
class Ticker24h(Base):
    __tablename__ = "tickers_24h"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False, index=True)
    price_change = Column(Float)
    price_change_pct = Column(Float)
    weighted_avg_price = Column(Float)
    last_price = Column(Float)
    volume = Column(Float)
    quote_volume = Column(Float)
    open_price = Column(Float)
    high_price = Column(Float)
    low_price = Column(Float)
    open_time = Column(BigInteger)
    close_time = Column(BigInteger)
    trades_count = Column(Integer)
    timestamp = Column(BigInteger)

    def to_dict(self):
        return {
            "symbol": self.symbol,
            "last_price": self.last_price,
            "price_change_pct": self.price_change_pct,
            "volume": self.volume, "quote_volume": self.quote_volume,
            "high_price": self.high_price, "low_price": self.low_price,
            "trades_count": self.trades_count,
            "timestamp": self.timestamp,
        }


# ──────────────────── 数据任务 ────────────────────
class DataTask(Base):
    __tablename__ = "data_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    task_type = Column(String(20), nullable=False)   # klines / trades / depth
    status = Column(String(20), default="pending")   # pending / running / completed / failed
    params = Column(Text)       # JSON 配置参数
    progress = Column(Float, default=0.0)
    message = Column(String(500), default="")
    records_fetched = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        import json
        return {
            "id": self.id, "symbol": self.symbol,
            "task_type": self.task_type, "status": self.status,
            "params": json.loads(self.params) if self.params else {},
            "progress": self.progress, "message": self.message,
            "records_fetched": self.records_fetched,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
