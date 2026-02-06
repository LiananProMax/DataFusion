"""DataFusion 全局配置"""
import os
from pathlib import Path

# ============ 基础路径 ============
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "datafusion.db"
DB_URL = f"sqlite+aiosqlite:///{DB_PATH}"

# ============ 服务配置 ============
HOST = os.getenv("DATAFUSION_HOST", "127.0.0.1")
PORT = int(os.getenv("DATAFUSION_PORT", "8888"))

# ============ 币安 API ============
BINANCE_BASE_URL = os.getenv(
    "BINANCE_BASE_URL", "https://api.binance.com"
)
BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "")

# 代理设置（可选，用于网络受限环境）
HTTP_PROXY = os.getenv("HTTP_PROXY", "")

# ============ 请求限制 ============
# 币安 API 权重限制: 1200/min
REQUEST_WEIGHT_LIMIT = 1200
REQUEST_INTERVAL = 60  # 秒
MAX_CONCURRENT_REQUESTS = 5
REQUEST_TIMEOUT = 30  # 秒

# ============ 数据采集默认参数 ============
DEFAULT_KLINE_LIMIT = 1000       # 每次请求最大K线数量
DEFAULT_TRADE_LIMIT = 1000       # 每次请求最大成交数量
DEFAULT_DEPTH_LIMIT = 1000       # 深度数据档位数

# K线周期选项
KLINE_INTERVALS = [
    "1m", "3m", "5m", "15m", "30m",
    "1h", "2h", "4h", "6h", "8h", "12h",
    "1d", "3d", "1w", "1M"
]
