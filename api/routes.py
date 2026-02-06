"""FastAPI REST 路由"""
import csv
import io
import json
import time
from typing import Optional

from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, delete, desc

from database.connection import AsyncSessionLocal
from database.models import Symbol, Kline, AggTrade, DepthSnapshot, Ticker24h, DataTask
from services import data_collector
from services.binance_client import binance

router = APIRouter(prefix="/api")


# ═══════════════════════════════════════════════
#                 连通性
# ═══════════════════════════════════════════════

@router.get("/ping")
async def ping():
    ok = await binance.ping()
    return {"binance": ok, "server": True}


@router.get("/stats")
async def stats():
    return await data_collector.get_statistics()


# ═══════════════════════════════════════════════
#              交易对管理
# ═══════════════════════════════════════════════

@router.get("/symbols")
async def list_symbols(tracked_only: bool = False):
    async with AsyncSessionLocal() as session:
        q = select(Symbol)
        if tracked_only:
            q = q.where(Symbol.is_tracked == True)
        q = q.order_by(Symbol.symbol)
        result = await session.execute(q)
        return [s.to_dict() for s in result.scalars().all()]


@router.post("/symbols/sync")
async def sync_symbols(quote_asset: str = "USDT"):
    count = await data_collector.sync_exchange_symbols(quote_asset)
    return {"synced": count, "quote_asset": quote_asset}


@router.post("/symbols/track")
async def track_symbol(symbol: str, track: bool = True):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Symbol).where(Symbol.symbol == symbol.upper()))
        sym = result.scalar_one_or_none()
        if not sym:
            sym = Symbol(symbol=symbol.upper(), is_tracked=track)
            session.add(sym)
        else:
            sym.is_tracked = track
        await session.commit()
        return sym.to_dict()


@router.delete("/symbols/{symbol}")
async def delete_symbol(symbol: str):
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Symbol).where(Symbol.symbol == symbol.upper()))
        await session.commit()
    return {"deleted": symbol.upper()}


# ═══════════════════════════════════════════════
#             K线数据
# ═══════════════════════════════════════════════

@router.post("/fetch/klines")
async def fetch_klines(
    symbol: str,
    interval: str = "1h",
    start_time: int = 0,
    end_time: int = 0,
):
    """创建K线采集任务"""
    if not start_time:
        start_time = int(time.time() * 1000) - 86400_000 * 7  # 默认7天
    if not end_time:
        end_time = int(time.time() * 1000)

    task = await data_collector.create_task(
        symbol=symbol.upper(),
        task_type="klines",
        params={"interval": interval, "start_time": start_time, "end_time": end_time},
    )
    data_collector.launch_task(task.id, "klines", symbol.upper(),
                               {"interval": interval, "start_time": start_time, "end_time": end_time})
    return {"task_id": task.id, "status": "started"}


@router.get("/data/klines")
async def query_klines(
    symbol: str,
    interval: str = "1h",
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
    limit: int = Query(default=500, le=5000),
    offset: int = 0,
):
    async with AsyncSessionLocal() as session:
        q = select(Kline).where(
            Kline.symbol == symbol.upper(),
            Kline.interval == interval,
        )
        if start_time:
            q = q.where(Kline.open_time >= start_time)
        if end_time:
            q = q.where(Kline.open_time <= end_time)
        q = q.order_by(Kline.open_time).offset(offset).limit(limit)
        result = await session.execute(q)
        rows = [k.to_dict() for k in result.scalars().all()]

        # 总数
        cq = select(func.count(Kline.id)).where(
            Kline.symbol == symbol.upper(), Kline.interval == interval)
        if start_time:
            cq = cq.where(Kline.open_time >= start_time)
        if end_time:
            cq = cq.where(Kline.open_time <= end_time)
        total = (await session.execute(cq)).scalar() or 0

    return {"data": rows, "total": total, "limit": limit, "offset": offset}


@router.get("/data/klines/symbols")
async def kline_symbols():
    """返回已有K线数据的交易对列表及统计"""
    async with AsyncSessionLocal() as session:
        q = select(
            Kline.symbol,
            Kline.interval,
            func.count(Kline.id).label("count"),
            func.min(Kline.open_time).label("min_time"),
            func.max(Kline.open_time).label("max_time"),
        ).group_by(Kline.symbol, Kline.interval)
        result = await session.execute(q)
        return [
            {"symbol": r.symbol, "interval": r.interval, "count": r.count,
             "min_time": r.min_time, "max_time": r.max_time}
            for r in result.all()
        ]


# ═══════════════════════════════════════════════
#             成交数据
# ═══════════════════════════════════════════════

@router.post("/fetch/trades")
async def fetch_trades(
    symbol: str,
    start_time: int = 0,
    end_time: int = 0,
):
    if not start_time:
        start_time = int(time.time() * 1000) - 3600_000  # 默认1小时
    if not end_time:
        end_time = int(time.time() * 1000)

    task = await data_collector.create_task(
        symbol=symbol.upper(), task_type="trades",
        params={"start_time": start_time, "end_time": end_time},
    )
    data_collector.launch_task(task.id, "trades", symbol.upper(),
                               {"start_time": start_time, "end_time": end_time})
    return {"task_id": task.id, "status": "started"}


@router.get("/data/trades")
async def query_trades(
    symbol: str,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
    limit: int = Query(default=500, le=5000),
    offset: int = 0,
):
    async with AsyncSessionLocal() as session:
        q = select(AggTrade).where(AggTrade.symbol == symbol.upper())
        if start_time:
            q = q.where(AggTrade.timestamp >= start_time)
        if end_time:
            q = q.where(AggTrade.timestamp <= end_time)
        q = q.order_by(AggTrade.timestamp.desc()).offset(offset).limit(limit)
        result = await session.execute(q)
        rows = [t.to_dict() for t in result.scalars().all()]

        cq = select(func.count(AggTrade.id)).where(AggTrade.symbol == symbol.upper())
        if start_time:
            cq = cq.where(AggTrade.timestamp >= start_time)
        if end_time:
            cq = cq.where(AggTrade.timestamp <= end_time)
        total = (await session.execute(cq)).scalar() or 0

    return {"data": rows, "total": total, "limit": limit, "offset": offset}


# ═══════════════════════════════════════════════
#             深度数据
# ═══════════════════════════════════════════════

@router.post("/fetch/depth")
async def fetch_depth(symbol: str, limit: int = 1000):
    task = await data_collector.create_task(
        symbol=symbol.upper(), task_type="depth",
        params={"limit": limit},
    )
    data_collector.launch_task(task.id, "depth", symbol.upper(), {"limit": limit})
    return {"task_id": task.id, "status": "started"}


@router.get("/data/depth")
async def query_depth(
    symbol: str,
    limit: int = Query(default=20, le=100),
):
    """获取最新的深度快照"""
    async with AsyncSessionLocal() as session:
        q = (select(DepthSnapshot)
             .where(DepthSnapshot.symbol == symbol.upper())
             .order_by(DepthSnapshot.timestamp.desc())
             .limit(1))
        result = await session.execute(q)
        snap = result.scalar_one_or_none()
        if not snap:
            raise HTTPException(404, f"暂无 {symbol.upper()} 的深度数据")
        return snap.to_dict()


@router.get("/data/depth/history")
async def query_depth_history(
    symbol: str,
    limit: int = Query(default=20, le=100),
):
    async with AsyncSessionLocal() as session:
        q = (select(DepthSnapshot)
             .where(DepthSnapshot.symbol == symbol.upper())
             .order_by(DepthSnapshot.timestamp.desc())
             .limit(limit))
        result = await session.execute(q)
        return [s.to_dict() for s in result.scalars().all()]


# ═══════════════════════════════════════════════
#             24h 行情
# ═══════════════════════════════════════════════

@router.post("/fetch/ticker")
async def fetch_ticker(symbol: str = ""):
    symbols = [symbol.upper()] if symbol else None
    count = await data_collector.collect_ticker_24h(symbols)
    return {"saved": count}


@router.get("/data/ticker")
async def query_ticker(symbol: str = ""):
    async with AsyncSessionLocal() as session:
        if symbol:
            q = (select(Ticker24h)
                 .where(Ticker24h.symbol == symbol.upper())
                 .order_by(Ticker24h.timestamp.desc()).limit(1))
            result = await session.execute(q)
            t = result.scalar_one_or_none()
            if not t:
                raise HTTPException(404, "暂无行情数据")
            return t.to_dict()
        else:
            # 每个交易对取最新一条
            subq = (select(
                Ticker24h.symbol,
                func.max(Ticker24h.id).label("max_id")
            ).group_by(Ticker24h.symbol)).subquery()
            q = select(Ticker24h).join(subq, Ticker24h.id == subq.c.max_id)
            result = await session.execute(q)
            return [t.to_dict() for t in result.scalars().all()]


# ═══════════════════════════════════════════════
#             实时价格（直通）
# ═══════════════════════════════════════════════

@router.get("/realtime/price")
async def realtime_price(symbol: str = ""):
    if symbol:
        return await binance.ticker_price(symbol.upper())
    return await binance.ticker_price()


@router.get("/realtime/klines")
async def realtime_klines(symbol: str, interval: str = "1h", limit: int = 100):
    raw = await binance.klines(symbol.upper(), interval, limit=min(limit, 1000))
    return [
        {"time": k[0], "open": float(k[1]), "high": float(k[2]),
         "low": float(k[3]), "close": float(k[4]), "volume": float(k[5])}
        for k in raw
    ]


# ═══════════════════════════════════════════════
#             任务管理
# ═══════════════════════════════════════════════

@router.get("/tasks")
async def list_tasks(
    status: str = "",
    limit: int = Query(default=50, le=200),
):
    async with AsyncSessionLocal() as session:
        q = select(DataTask).order_by(desc(DataTask.id))
        if status:
            q = q.where(DataTask.status == status)
        q = q.limit(limit)
        result = await session.execute(q)
        return [t.to_dict() for t in result.scalars().all()]


@router.get("/tasks/{task_id}")
async def get_task(task_id: int):
    async with AsyncSessionLocal() as session:
        task = await session.get(DataTask, task_id)
        if not task:
            raise HTTPException(404, "任务不存在")
        return task.to_dict()


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: int):
    ok = await data_collector.cancel_task(task_id)
    return {"cancelled": ok}


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: int):
    async with AsyncSessionLocal() as session:
        await session.execute(delete(DataTask).where(DataTask.id == task_id))
        await session.commit()
    return {"deleted": task_id}


# ═══════════════════════════════════════════════
#             数据导出
# ═══════════════════════════════════════════════

@router.get("/export/klines")
async def export_klines(
    symbol: str,
    interval: str = "1h",
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
    fmt: str = "csv",
):
    async with AsyncSessionLocal() as session:
        q = select(Kline).where(
            Kline.symbol == symbol.upper(), Kline.interval == interval
        ).order_by(Kline.open_time)
        if start_time:
            q = q.where(Kline.open_time >= start_time)
        if end_time:
            q = q.where(Kline.open_time <= end_time)
        result = await session.execute(q)
        rows = result.scalars().all()

    if fmt == "json":
        content = json.dumps([k.to_dict() for k in rows], ensure_ascii=False)
        return StreamingResponse(
            io.BytesIO(content.encode()),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename={symbol}_{interval}_klines.json"},
        )

    # CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["open_time", "open", "high", "low", "close", "volume",
                     "close_time", "quote_volume", "trades_count"])
    for k in rows:
        writer.writerow([k.open_time, k.open, k.high, k.low, k.close,
                        k.volume, k.close_time, k.quote_volume, k.trades_count])
    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={symbol}_{interval}_klines.csv"},
    )


@router.get("/export/trades")
async def export_trades(
    symbol: str,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
):
    async with AsyncSessionLocal() as session:
        q = select(AggTrade).where(AggTrade.symbol == symbol.upper()).order_by(AggTrade.timestamp)
        if start_time:
            q = q.where(AggTrade.timestamp >= start_time)
        if end_time:
            q = q.where(AggTrade.timestamp <= end_time)
        result = await session.execute(q)
        rows = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["agg_trade_id", "price", "quantity", "timestamp", "is_buyer_maker"])
    for t in rows:
        writer.writerow([t.agg_trade_id, t.price, t.quantity, t.timestamp, t.is_buyer_maker])
    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={symbol}_trades.csv"},
    )


# ═══════════════════════════════════════════════
#             数据清理
# ═══════════════════════════════════════════════

@router.delete("/data/klines")
async def clear_klines(symbol: str, interval: str = ""):
    async with AsyncSessionLocal() as session:
        q = delete(Kline).where(Kline.symbol == symbol.upper())
        if interval:
            q = q.where(Kline.interval == interval)
        result = await session.execute(q)
        await session.commit()
        return {"deleted": result.rowcount}


@router.delete("/data/trades")
async def clear_trades(symbol: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            delete(AggTrade).where(AggTrade.symbol == symbol.upper()))
        await session.commit()
        return {"deleted": result.rowcount}


@router.delete("/data/depth")
async def clear_depth(symbol: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            delete(DepthSnapshot).where(DepthSnapshot.symbol == symbol.upper()))
        await session.commit()
        return {"deleted": result.rowcount}
