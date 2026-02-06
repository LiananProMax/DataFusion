"""币安 REST API 异步客户端"""
import asyncio
import logging
import time
from typing import Optional

import httpx

import config

logger = logging.getLogger("datafusion.binance")


class BinanceClient:
    """封装币安公开市场数据 API"""

    def __init__(self):
        self._base = config.BINANCE_BASE_URL
        self._timeout = config.REQUEST_TIMEOUT
        self._client: Optional[httpx.AsyncClient] = None
        # 简易令牌桶限速
        self._weight_used = 0
        self._weight_reset_at = time.monotonic() + config.REQUEST_INTERVAL

    # ─────── 生命周期 ───────

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            proxies = config.HTTP_PROXY or None
            self._client = httpx.AsyncClient(
                base_url=self._base,
                timeout=self._timeout,
                proxy=proxies,
                headers={"X-MBX-APIKEY": config.BINANCE_API_KEY} if config.BINANCE_API_KEY else {},
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ─────── 限速 ───────

    async def _check_weight(self, weight: int = 1):
        now = time.monotonic()
        if now >= self._weight_reset_at:
            self._weight_used = 0
            self._weight_reset_at = now + config.REQUEST_INTERVAL
        if self._weight_used + weight > config.REQUEST_WEIGHT_LIMIT:
            sleep_for = self._weight_reset_at - now
            logger.warning("API 权重耗尽, 等待 %.1f 秒", sleep_for)
            await asyncio.sleep(sleep_for)
            self._weight_used = 0
            self._weight_reset_at = time.monotonic() + config.REQUEST_INTERVAL
        self._weight_used += weight

    # ─────── 通用请求 ───────

    async def _request(self, method: str, path: str, params: dict = None, weight: int = 1):
        await self._check_weight(weight)
        client = await self._get_client()
        try:
            resp = await client.request(method, path, params=params)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as e:
            logger.error("HTTP %s  %s  params=%s  body=%s", e.response.status_code, path, params, e.response.text[:300])
            raise
        except httpx.RequestError as e:
            logger.error("请求异常 %s: %s", path, e)
            raise

    # ═══════════════════════════════════════════
    #              公开 API 方法
    # ═══════════════════════════════════════════

    async def ping(self) -> bool:
        """连通性测试"""
        try:
            await self._request("GET", "/api/v3/ping")
            return True
        except Exception:
            return False

    async def server_time(self) -> int:
        data = await self._request("GET", "/api/v3/time")
        return data["serverTime"]

    # ──────────── 交易所信息 ────────────

    async def exchange_info(self, symbols: list[str] | None = None) -> dict:
        params = {}
        if symbols:
            import json
            params["symbols"] = json.dumps(symbols)
        return await self._request("GET", "/api/v3/exchangeInfo", params, weight=10)

    # ──────────── K线数据 ────────────

    async def klines(
        self,
        symbol: str,
        interval: str,
        start_time: int | None = None,
        end_time: int | None = None,
        limit: int = 1000,
    ) -> list[list]:
        """
        返回原始 K 线列表, 每条:
        [open_time, open, high, low, close, volume,
         close_time, quote_vol, trades, taker_buy_base, taker_buy_quote, ignore]
        """
        params = {"symbol": symbol, "interval": interval, "limit": min(limit, 1000)}
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time
        return await self._request("GET", "/api/v3/klines", params, weight=2)

    async def klines_full(
        self,
        symbol: str,
        interval: str,
        start_time: int,
        end_time: int,
        on_progress=None,
    ) -> list[list]:
        """分页获取完整 K 线历史"""
        all_data: list[list] = []
        current = start_time
        total_span = end_time - start_time
        while current < end_time:
            batch = await self.klines(symbol, interval, start_time=current, end_time=end_time)
            if not batch:
                break
            all_data.extend(batch)
            last_close = batch[-1][6]
            if last_close >= end_time or len(batch) < 1000:
                break
            current = last_close + 1
            if on_progress and total_span > 0:
                pct = min((current - start_time) / total_span * 100, 100)
                await on_progress(pct, len(all_data))
            await asyncio.sleep(0.1)
        return all_data

    # ──────────── 逐笔归集成交 ────────────

    async def agg_trades(
        self,
        symbol: str,
        start_time: int | None = None,
        end_time: int | None = None,
        from_id: int | None = None,
        limit: int = 1000,
    ) -> list[dict]:
        params = {"symbol": symbol, "limit": min(limit, 1000)}
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time
        if from_id is not None:
            params["fromId"] = from_id
        return await self._request("GET", "/api/v3/aggTrades", params, weight=2)

    async def agg_trades_full(
        self,
        symbol: str,
        start_time: int,
        end_time: int,
        on_progress=None,
    ) -> list[dict]:
        """分页获取完整成交记录"""
        all_data: list[dict] = []
        current = start_time
        total_span = end_time - start_time
        while current < end_time:
            # 币安限制 startTime-endTime 跨度不超过 1h, 这里按 1h 分片
            chunk_end = min(current + 3600_000, end_time)
            batch = await self.agg_trades(symbol, start_time=current, end_time=chunk_end)
            if batch:
                all_data.extend(batch)
            current = chunk_end + 1
            if on_progress and total_span > 0:
                pct = min((current - start_time) / total_span * 100, 100)
                await on_progress(pct, len(all_data))
            await asyncio.sleep(0.1)
        return all_data

    # ──────────── 深度数据 ────────────

    async def depth(self, symbol: str, limit: int = 1000) -> dict:
        """获取当前深度快照 (bids / asks)"""
        weight = 5 if limit <= 100 else (10 if limit <= 500 else 50)
        params = {"symbol": symbol, "limit": min(limit, 5000)}
        return await self._request("GET", "/api/v3/depth", params, weight=weight)

    # ──────────── 24h行情 ────────────

    async def ticker_24h(self, symbol: str | None = None) -> dict | list:
        params = {}
        weight = 1
        if symbol:
            params["symbol"] = symbol
        else:
            weight = 40
        return await self._request("GET", "/api/v3/ticker/24hr", params, weight=weight)

    async def ticker_price(self, symbol: str | None = None) -> dict | list:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return await self._request("GET", "/api/v3/ticker/price", params, weight=2)


# 全局单例
binance = BinanceClient()
