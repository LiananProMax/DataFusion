# DataFusion — 量化数据聚合平台

> 基于币安 API 的量化交易数据采集、存储与服务平台

## 功能特性

| 模块 | 说明 |
|------|------|
| **K线数据** | 支持所有周期（1m ~ 1M）的 OHLCV 历史数据采集与图表展示 |
| **成交数据** | 逐笔归集成交（Aggregated Trades）批量采集 |
| **深度数据** | 订单簿深度快照获取与可视化 |
| **市场概览** | 实时价格查看 + 24h 行情保存 |
| **任务管理** | 后台异步采集，支持进度追踪、取消 |
| **REST API** | 完整的 RESTful 接口，供量化程序调用 |
| **数据导出** | CSV / JSON 格式导出 |
| **Web UI** | 精美暗色主题仪表盘，可视化管理 |

## 技术栈

- **后端**: Python + FastAPI + SQLAlchemy (async)
- **数据库**: SQLite (通过 aiosqlite 异步访问)
- **HTTP**: httpx (异步 HTTP 客户端)
- **前端**: 原生 HTML/CSS/JS + TradingView Lightweight Charts
- **数据源**: 币安公开 REST API

## 快速开始

### 1. 安装依赖

```bash
cd DataFusion
pip install -r requirements.txt
```

### 2. 启动服务

```bash
python main.py
```

服务默认运行在 `http://127.0.0.1:8888`

### 3. 打开浏览器

访问 http://127.0.0.1:8888 即可使用 Web 界面

## 配置说明

通过环境变量配置（可选）：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DATAFUSION_HOST` | `127.0.0.1` | 监听地址 |
| `DATAFUSION_PORT` | `8888` | 监听端口 |
| `BINANCE_BASE_URL` | `https://api.binance.com` | 币安 API 地址 |
| `BINANCE_API_KEY` | (空) | API Key（公开接口不需要） |
| `HTTP_PROXY` | (空) | HTTP 代理地址 |

## API 接口文档

启动后访问 http://127.0.0.1:8888/docs 查看完整 Swagger 文档。

### 主要接口

```
GET  /api/ping                    # 连通性测试
GET  /api/stats                   # 数据库统计

POST /api/symbols/sync            # 同步交易对
GET  /api/symbols                 # 查询交易对

POST /api/fetch/klines            # 采集K线
GET  /api/data/klines             # 查询K线
GET  /api/data/klines/symbols     # K线数据概览

POST /api/fetch/trades            # 采集成交
GET  /api/data/trades             # 查询成交

POST /api/fetch/depth             # 获取深度
GET  /api/data/depth              # 查询深度

GET  /api/realtime/price          # 实时价格（直通）
GET  /api/realtime/klines         # 实时K线（直通）

GET  /api/tasks                   # 任务列表
POST /api/tasks/{id}/cancel       # 取消任务

GET  /api/export/klines           # 导出K线CSV
GET  /api/export/trades           # 导出成交CSV
```

## 项目结构

```
DataFusion/
├── main.py                 # 应用入口
├── config.py               # 全局配置
├── requirements.txt        # Python 依赖
├── database/
│   ├── connection.py       # 数据库连接
│   └── models.py           # ORM 数据模型
├── services/
│   ├── binance_client.py   # 币安 API 客户端
│   └── data_collector.py   # 数据采集服务
├── api/
│   └── routes.py           # REST 路由
├── templates/
│   └── index.html          # Web UI 页面
├── static/
│   ├── css/style.css       # 样式
│   └── js/app.js           # 前端逻辑
└── data/
    └── datafusion.db       # SQLite 数据库（自动创建）
```
