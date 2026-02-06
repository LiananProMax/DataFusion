"""数据采集与任务管理"""
import asyncio
import json
import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select, func, delete
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert

from database.connection import AsyncSessionLocal
from database.models import Kline, AggTrade, DepthSnapshot, Ticker24h, DataTask, Symbol
from services.binance_client import binance

logger = logging.getLogger("datafusion.collector")

# 后台任务引用（供取消）
_running_tasks: dict[int, asyncio.Task] = {}


# ═══════════════════════════════════════════════
#               符号管理
# ═══════════════════════════════════════════════

async def sync_exchange_symbols(quote_asset: str = "USDT") -> int:
    """从币安同步交易对到本地数据库"""
    info = await binance.exchange_info()
    count = 0
    async with AsyncSessionLocal() as session:
        for s in info.get("symbols", []):
            if s.get("quoteAsset") != quote_asset:
                continue
            stmt = sqlite_upsert(Symbol).values(
                symbol=s["symbol"],
                base_asset=s["baseAsset"],
                quote_asset=s["quoteAsset"],
                status=s["status"],
            ).on_conflict_do_update(
                index_elements=["symbol"],
                set_={"status": s["status"],
                       "updated_at": datetime.now(timezone.utc)},
            )
            await session.execute(stmt)
            count += 1
        await session.commit()
    logger.info("同步了 %d 个 %s 交易对", count, quote_asset)
    return count


# ═══════════════════════════════════════════════
#               K线采集
# ═══════════════════════════════════════════════

async def collect_klines(
    symbol: str,
    interval: str,
    start_time: int,
    end_time: int,
    task_id: int | None = None,
):
    """采集 K 线数据并写入数据库"""
    total = 0

    async def _progress(pct, cnt):
        nonlocal total
        total = cnt
        if task_id:
            await _update_task(task_id, progress=pct, records_fetched=cnt,
                               message=f"已获取 {cnt} 条K线")

    try:
        if task_id:
            await _update_task(task_id, status="running", message="开始采集K线…")

        raw = await binance.klines_full(symbol, interval, start_time, end_time, _progress)

        async with AsyncSessionLocal() as session:
            for k in raw:
                stmt = sqlite_upsert(Kline).values(
                    symbol=symbol, interval=interval,
                    open_time=int(k[0]),
                    open=float(k[1]), high=float(k[2]),
                    low=float(k[3]), close=float(k[4]),
                    volume=float(k[5]),
                    close_time=int(k[6]),
                    quote_volume=float(k[7]),
                    trades_count=int(k[8]),
                    taker_buy_base_vol=float(k[9]),
                    taker_buy_quote_vol=float(k[10]),
                ).on_conflict_do_nothing()
                await session.execute(stmt)
            await session.commit()
            total = len(raw)

        if task_id:
            await _update_task(task_id, status="completed", progress=100,
                               records_fetched=total, message=f"完成, 共 {total} 条K线")
        logger.info("K线采集完成: %s %s, %d 条", symbol, interval, total)
    except Exception as e:
        logger.exception("K线采集失败")
        if task_id:
            await _update_task(task_id, status="failed", message=str(e)[:400])
        raise


# ═══════════════════════════════════════════════
#              成交数据采集
# ═══════════════════════════════════════════════

async def collect_agg_trades(
    symbol: str,
    start_time: int,
    end_time: int,
    task_id: int | None = None,
):
    total = 0

    async def _progress(pct, cnt):
        nonlocal total
        total = cnt
        if task_id:
            await _update_task(task_id, progress=pct, records_fetched=cnt,
                               message=f"已获取 {cnt} 条成交")

    try:
        if task_id:
            await _update_task(task_id, status="running", message="开始采集成交数据…")

        raw = await binance.agg_trades_full(symbol, start_time, end_time, _progress)

        async with AsyncSessionLocal() as session:
            for t in raw:
                stmt = sqlite_upsert(AggTrade).values(
                    symbol=symbol,
                    agg_trade_id=t["a"],
                    price=float(t["p"]),
                    quantity=float(t["q"]),
                    first_trade_id=t["f"],
                    last_trade_id=t["l"],
                    timestamp=t["T"],
                    is_buyer_maker=t["m"],
                ).on_conflict_do_nothing()
                await session.execute(stmt)
            await session.commit()
            total = len(raw)

        if task_id:
            await _update_task(task_id, status="completed", progress=100,
                               records_fetched=total, message=f"完成, 共 {total} 条成交")
        logger.info("成交采集完成: %s, %d 条", symbol, total)
    except Exception as e:
        logger.exception("成交采集失败")
        if task_id:
            await _update_task(task_id, status="failed", message=str(e)[:400])
        raise


# ═══════════════════════════════════════════════
#              深度快照采集
# ═══════════════════════════════════════════════

async def collect_depth_snapshot(
    symbol: str,
    limit: int = 1000,
    task_id: int | None = None,
):
    try:
        if task_id:
            await _update_task(task_id, status="running", message="获取深度快照…")

        data = await binance.depth(symbol, limit)
        ts = int(time.time() * 1000)

        async with AsyncSessionLocal() as session:
            snap = DepthSnapshot(
                symbol=symbol,
                timestamp=ts,
                last_update_id=data.get("lastUpdateId"),
                bids=json.dumps(data.get("bids", [])),
                asks=json.dumps(data.get("asks", [])),
            )
            session.add(snap)
            await session.commit()

        if task_id:
            await _update_task(task_id, status="completed", progress=100,
                               records_fetched=1, message="深度快照保存成功")
        logger.info("深度快照已保存: %s, %d 档", symbol, limit)
    except Exception as e:
        logger.exception("深度采集失败")
        if task_id:
            await _update_task(task_id, status="failed", message=str(e)[:400])
        raise


# ═══════════════════════════════════════════════
#              24h 行情采集
# ═══════════════════════════════════════════════

async def collect_ticker_24h(symbols: list[str] | None = None):
    """拉取 24h 行情并存入数据库"""
    if symbols:
        results = []
        for s in symbols:
            t = await binance.ticker_24h(s)
            results.append(t)
    else:
        results = await binance.ticker_24h()

    ts = int(time.time() * 1000)
    async with AsyncSessionLocal() as session:
        for t in results:
            ticker = Ticker24h(
                symbol=t["symbol"],
                price_change=float(t.get("priceChange", 0)),
                price_change_pct=float(t.get("priceChangePercent", 0)),
                weighted_avg_price=float(t.get("weightedAvgPrice", 0)),
                last_price=float(t.get("lastPrice", 0)),
                volume=float(t.get("volume", 0)),
                quote_volume=float(t.get("quoteVolume", 0)),
                open_price=float(t.get("openPrice", 0)),
                high_price=float(t.get("highPrice", 0)),
                low_price=float(t.get("lowPrice", 0)),
                open_time=int(t.get("openTime", 0)),
                close_time=int(t.get("closeTime", 0)),
                trades_count=int(t.get("count", 0)),
                timestamp=ts,
            )
            session.add(ticker)
        await session.commit()
    logger.info("24h 行情已保存: %d 条", len(results))
    return len(results)


# ═══════════════════════════════════════════════
#              任务管理
# ═══════════════════════════════════════════════

async def create_task(symbol: str, task_type: str, params: dict) -> DataTask:
    async with AsyncSessionLocal() as session:
        task = DataTask(
            symbol=symbol,
            task_type=task_type,
            params=json.dumps(params),
            status="pending",
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)
        return task


async def _update_task(task_id: int, **kwargs):
    async with AsyncSessionLocal() as session:
        task = await session.get(DataTask, task_id)
        if task:
            for k, v in kwargs.items():
                setattr(task, k, v)
            task.updated_at = datetime.now(timezone.utc)
            await session.commit()


async def run_task_async(task_id: int, task_type: str, symbol: str, params: dict):
    """在后台协程中执行任务"""
    try:
        if task_type == "klines":
            await collect_klines(
                symbol=symbol,
                interval=params.get("interval", "1h"),
                start_time=params["start_time"],
                end_time=params["end_time"],
                task_id=task_id,
            )
        elif task_type == "trades":
            await collect_agg_trades(
                symbol=symbol,
                start_time=params["start_time"],
                end_time=params["end_time"],
                task_id=task_id,
            )
        elif task_type == "depth":
            await collect_depth_snapshot(
                symbol=symbol,
                limit=params.get("limit", 1000),
                task_id=task_id,
            )
    finally:
        _running_tasks.pop(task_id, None)


def launch_task(task_id: int, task_type: str, symbol: str, params: dict):
    """启动后台任务"""
    loop = asyncio.get_event_loop()
    coro = run_task_async(task_id, task_type, symbol, params)
    t = loop.create_task(coro)
    _running_tasks[task_id] = t
    return t


async def cancel_task(task_id: int) -> bool:
    t = _running_tasks.get(task_id)
    if t and not t.done():
        t.cancel()
        await _update_task(task_id, status="failed", message="已取消")
        _running_tasks.pop(task_id, None)
        return True
    return False


# ═══════════════════════════════════════════════
#              统计信息
# ═══════════════════════════════════════════════

async def get_statistics() -> dict:
    """获取数据库统计信息"""
    from config import DB_PATH
    stats: dict = {}
    async with AsyncSessionLocal() as session:
        for label, model in [("klines", Kline), ("agg_trades", AggTrade),
                             ("depth_snapshots", DepthSnapshot), ("tickers", Ticker24h),
                             ("symbols", Symbol), ("tasks", DataTask)]:
            result = await session.execute(select(func.count(model.id)))
            stats[label] = result.scalar() or 0

        # K线覆盖的交易对数
        result = await session.execute(
            select(func.count(func.distinct(Kline.symbol)))
        )
        stats["kline_symbols"] = result.scalar() or 0

        # 最新任务
        result = await session.execute(
            select(DataTask).order_by(DataTask.id.desc()).limit(10)
        )
        stats["recent_tasks"] = [t.to_dict() for t in result.scalars().all()]

    # 数据库文件大小
    if DB_PATH.exists():
        size_bytes = DB_PATH.stat().st_size
        if size_bytes > 1_073_741_824:
            stats["db_size"] = f"{size_bytes / 1_073_741_824:.2f} GB"
        else:
            stats["db_size"] = f"{size_bytes / 1_048_576:.2f} MB"
    else:
        stats["db_size"] = "0 MB"

    return stats
