/* ═══════════════════════════════════════════════
   DataFusion — 前端应用
   ═══════════════════════════════════════════════ */

// ─────────────────── API 客户端 ───────────────────

const API = {
  async get(url) {
    const r = await fetch('/api' + url);
    if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
    return r.json();
  },
  async post(url, params = {}) {
    const query = new URLSearchParams(params).toString();
    const r = await fetch('/api' + url + (query ? '?' + query : ''), { method: 'POST' });
    if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
    return r.json();
  },
  async del(url) {
    const r = await fetch('/api' + url, { method: 'DELETE' });
    if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
    return r.json();
  }
};

// ─────────────────── 工具函数 ───────────────────

function $(sel, ctx = document) { return ctx.querySelector(sel); }
function $$(sel, ctx = document) { return [...ctx.querySelectorAll(sel)]; }

function fmtTime(ms) {
  if (!ms) return '-';
  return new Date(ms).toLocaleString('zh-CN', {
    month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit'
  });
}
function fmtDate(ms) {
  if (!ms) return '-';
  return new Date(ms).toLocaleDateString('zh-CN');
}
function fmtNum(n, d = 2) {
  if (n == null || isNaN(n)) return '-';
  return Number(n).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
}
function fmtVol(n) {
  if (n == null) return '-';
  if (n >= 1e9) return (n / 1e9).toFixed(2) + 'B';
  if (n >= 1e6) return (n / 1e6).toFixed(2) + 'M';
  if (n >= 1e3) return (n / 1e3).toFixed(1) + 'K';
  return n.toFixed(2);
}

function toDateInputValue(ms) {
  const d = new Date(ms);
  return d.toISOString().slice(0, 10);
}
function fromDateInput(val) {
  return new Date(val + 'T00:00:00').getTime();
}

// ─────────────────── Toast ───────────────────

function toast(msg, type = 'info') {
  const icons = { success: 'check_circle', error: 'error', info: 'info' };
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `
    <span class="material-symbols-rounded">${icons[type] || 'info'}</span>
    <span class="toast-msg">${msg}</span>
    <span class="material-symbols-rounded toast-close" onclick="this.parentElement.remove()">close</span>`;
  $('#toastContainer').appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

// ─────────────────── 时钟 ───────────────────

function updateClock() {
  const el = $('#clock');
  if (el) el.textContent = new Date().toLocaleTimeString('zh-CN');
}
setInterval(updateClock, 1000);
updateClock();

// ─────────────────── 侧边栏 ───────────────────

$('#menuToggle').addEventListener('click', () => {
  $('#sidebar').classList.toggle('open');
});

// ─────────────────── 路由 ───────────────────

const pages = {
  dashboard: { title: '仪表盘',    render: renderDashboard },
  klines:    { title: 'K线数据',   render: renderKlines },
  trades:    { title: '成交数据',  render: renderTrades },
  depth:     { title: '深度数据',  render: renderDepth },
  market:    { title: '市场概览',  render: renderMarket },
  tasks:     { title: '任务管理',  render: renderTasks },
};

function navigate(page) {
  const p = pages[page];
  if (!p) return navigate('dashboard');

  $$('.nav-link').forEach(n => n.classList.toggle('active', n.dataset.page === page));
  $('#pageTitle').textContent = p.title;
  $('#sidebar').classList.remove('open');
  p.render($('#contentArea'));
}

window.addEventListener('hashchange', () => navigate(location.hash.slice(1)));

// ─────────────────── API 状态检测 ───────────────────

async function checkAPI() {
  const el = $('#apiStatusDot');
  try {
    const data = await API.get('/ping');
    if (data.binance) {
      el.className = 'api-status online';
      el.querySelector('.status-label').textContent = '币安已连接';
    } else {
      el.className = 'api-status offline';
      el.querySelector('.status-label').textContent = '币安不可达';
    }
  } catch {
    el.className = 'api-status offline';
    el.querySelector('.status-label').textContent = '服务异常';
  }
}

async function loadDBSize() {
  try {
    const s = await API.get('/stats');
    $('#dbSizeLabel').textContent = '数据库: ' + s.db_size;
  } catch {}
}

// ═══════════════════════════════════════════════
//             仪表盘
// ═══════════════════════════════════════════════

async function renderDashboard(container) {
  container.innerHTML = '<div class="loading-overlay"><div class="loader"></div>加载中…</div>';
  try {
    const stats = await API.get('/stats');
    container.innerHTML = `
      <div class="stats-grid">
        <div class="stat-card">
          <span class="stat-label">K线记录</span>
          <span class="stat-value">${stats.klines.toLocaleString()}</span>
          <span class="stat-sub">${stats.kline_symbols} 个交易对</span>
        </div>
        <div class="stat-card accent-green">
          <span class="stat-label">成交记录</span>
          <span class="stat-value">${stats.agg_trades.toLocaleString()}</span>
        </div>
        <div class="stat-card accent-orange">
          <span class="stat-label">深度快照</span>
          <span class="stat-value">${stats.depth_snapshots.toLocaleString()}</span>
        </div>
        <div class="stat-card accent-red">
          <span class="stat-label">交易对</span>
          <span class="stat-value">${stats.symbols.toLocaleString()}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">数据库大小</span>
          <span class="stat-value">${stats.db_size}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">任务总数</span>
          <span class="stat-value">${stats.tasks}</span>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-title">
            <span class="material-symbols-rounded">task_alt</span>
            最近任务
          </div>
          <div id="dashRecentTasks"></div>
        </div>
        <div class="card">
          <div class="card-title">
            <span class="material-symbols-rounded">rocket_launch</span>
            快捷操作
          </div>
          <div style="display:flex;flex-direction:column;gap:10px;">
            <button class="btn btn-primary" onclick="quickSyncSymbols()">
              <span class="material-symbols-rounded">sync</span> 同步 USDT 交易对
            </button>
            <button class="btn btn-secondary" onclick="location.hash='klines'">
              <span class="material-symbols-rounded">candlestick_chart</span> 采集K线数据
            </button>
            <button class="btn btn-secondary" onclick="location.hash='trades'">
              <span class="material-symbols-rounded">swap_vert</span> 采集成交数据
            </button>
            <button class="btn btn-secondary" onclick="location.hash='depth'">
              <span class="material-symbols-rounded">menu_book</span> 获取深度快照
            </button>
            <button class="btn btn-secondary" onclick="location.hash='market'">
              <span class="material-symbols-rounded">monitoring</span> 查看市场行情
            </button>
          </div>
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <div class="card-title">
          <span class="material-symbols-rounded">database</span>
          已有K线数据概览
        </div>
        <div id="dashKlineOverview"></div>
      </div>
    `;

    // 渲染最近任务
    renderTasksTable(stats.recent_tasks, $('#dashRecentTasks'), true);

    // 渲染K线概览
    try {
      const kstats = await API.get('/data/klines/symbols');
      if (kstats.length === 0) {
        $('#dashKlineOverview').innerHTML = '<div class="empty-state"><span class="material-symbols-rounded">inbox</span><p>暂无K线数据, 点击上方"采集K线数据"开始</p></div>';
      } else {
        let html = '<div class="table-wrap"><table><thead><tr><th>交易对</th><th>周期</th><th>记录数</th><th>起始时间</th><th>结束时间</th></tr></thead><tbody>';
        kstats.forEach(k => {
          html += `<tr><td><strong>${k.symbol}</strong></td><td>${k.interval}</td><td>${k.count.toLocaleString()}</td><td>${fmtDate(k.min_time)}</td><td>${fmtDate(k.max_time)}</td></tr>`;
        });
        html += '</tbody></table></div>';
        $('#dashKlineOverview').innerHTML = html;
      }
    } catch { $('#dashKlineOverview').innerHTML = '<p class="text-muted">加载失败</p>'; }

  } catch (e) {
    container.innerHTML = `<div class="empty-state"><span class="material-symbols-rounded">error</span><p>加载失败: ${e.message}</p></div>`;
  }
}

async function quickSyncSymbols() {
  try {
    toast('正在同步交易对…', 'info');
    const r = await API.post('/symbols/sync', { quote_asset: 'USDT' });
    toast(`已同步 ${r.synced} 个USDT交易对`, 'success');
    renderDashboard($('#contentArea'));
  } catch (e) {
    toast('同步失败: ' + e.message, 'error');
  }
}

// ═══════════════════════════════════════════════
//             K线数据
// ═══════════════════════════════════════════════

let klineChart = null;
let klineSeries = null;
let klineVolSeries = null;

async function renderKlines(container) {
  const now = Date.now();
  const weekAgo = now - 7 * 86400_000;

  container.innerHTML = `
    <div class="form-row">
      <div class="form-group">
        <label>交易对</label>
        <input type="text" id="kSymbol" value="BTCUSDT" placeholder="如 BTCUSDT" style="width:140px">
      </div>
      <div class="form-group">
        <label>K线周期</label>
        <select id="kInterval" style="width:100px">
          <option value="1m">1分钟</option>
          <option value="5m">5分钟</option>
          <option value="15m">15分钟</option>
          <option value="30m">30分钟</option>
          <option value="1h" selected>1小时</option>
          <option value="4h">4小时</option>
          <option value="1d">1天</option>
          <option value="1w">1周</option>
        </select>
      </div>
      <div class="form-group">
        <label>开始日期</label>
        <input type="date" id="kStart" value="${toDateInputValue(weekAgo)}">
      </div>
      <div class="form-group">
        <label>结束日期</label>
        <input type="date" id="kEnd" value="${toDateInputValue(now)}">
      </div>
      <button class="btn btn-primary" id="kFetchBtn" onclick="fetchKlines()">
        <span class="material-symbols-rounded">download</span> 采集数据
      </button>
      <button class="btn btn-secondary" onclick="loadKlineChart()">
        <span class="material-symbols-rounded">show_chart</span> 加载图表
      </button>
      <button class="btn btn-secondary" onclick="exportKlines()">
        <span class="material-symbols-rounded">file_download</span> 导出CSV
      </button>
    </div>

    <div class="chart-container" id="klineChartEl"></div>

    <div class="card" style="margin-top:16px">
      <div class="card-title">
        <span class="material-symbols-rounded">table_chart</span>
        数据表
      </div>
      <div id="klineTable"></div>
      <div class="pagination" id="klinePagination"></div>
    </div>
  `;

  loadKlineChart();
}

async function fetchKlines() {
  const symbol = $('#kSymbol').value.trim().toUpperCase();
  const interval = $('#kInterval').value;
  const start_time = fromDateInput($('#kStart').value);
  const end_time = fromDateInput($('#kEnd').value) + 86400_000;
  if (!symbol) return toast('请输入交易对', 'error');
  try {
    const r = await API.post('/fetch/klines', { symbol, interval, start_time, end_time });
    toast(`K线采集任务已启动 (ID: ${r.task_id})`, 'success');
    // 轮询任务状态
    pollTask(r.task_id, () => loadKlineChart());
  } catch (e) { toast('请求失败: ' + e.message, 'error'); }
}

async function loadKlineChart() {
  const symbol = $('#kSymbol')?.value?.trim().toUpperCase() || 'BTCUSDT';
  const interval = $('#kInterval')?.value || '1h';
  const chartEl = $('#klineChartEl');
  if (!chartEl) return;

  try {
    // 先尝试本地数据
    let data;
    const res = await API.get(`/data/klines?symbol=${symbol}&interval=${interval}&limit=1000`);
    if (res.data && res.data.length > 0) {
      data = res.data.map(k => ({
        time: Math.floor(k.open_time / 1000),
        open: k.open, high: k.high, low: k.low, close: k.close,
      }));
    } else {
      // 回退到实时API
      const rt = await API.get(`/realtime/klines?symbol=${symbol}&interval=${interval}&limit=200`);
      data = rt.map(k => ({
        time: Math.floor(k.time / 1000),
        open: k.open, high: k.high, low: k.low, close: k.close,
      }));
    }

    // 去重并排序
    const seen = new Set();
    data = data.filter(d => { if (seen.has(d.time)) return false; seen.add(d.time); return true; })
               .sort((a, b) => a.time - b.time);

    chartEl.innerHTML = '';
    klineChart = LightweightCharts.createChart(chartEl, {
      width: chartEl.clientWidth,
      height: 420,
      layout: {
        background: { color: '#141829' },
        textColor: '#94a3b8',
      },
      grid: {
        vertLines: { color: '#1e254020' },
        horzLines: { color: '#1e254020' },
      },
      crosshair: { mode: 0 },
      timeScale: { timeVisible: true, borderColor: '#1e2540' },
      rightPriceScale: { borderColor: '#1e2540' },
    });

    klineSeries = klineChart.addCandlestickSeries({
      upColor: '#22c55e', downColor: '#ef4444',
      borderUpColor: '#22c55e', borderDownColor: '#ef4444',
      wickUpColor: '#22c55e88', wickDownColor: '#ef444488',
    });
    klineSeries.setData(data);
    klineChart.timeScale().fitContent();

    // 响应式
    const ro = new ResizeObserver(() => {
      if (klineChart) klineChart.applyOptions({ width: chartEl.clientWidth });
    });
    ro.observe(chartEl);

    // 加载数据表
    loadKlineTable(symbol, interval, 0);
  } catch (e) {
    chartEl.innerHTML = `<div class="empty-state"><span class="material-symbols-rounded">show_chart</span><p>加载图表失败: ${e.message}</p></div>`;
  }
}

async function loadKlineTable(symbol, interval, offset = 0) {
  const tableEl = $('#klineTable');
  const pagEl = $('#klinePagination');
  if (!tableEl) return;

  const limit = 50;
  try {
    const res = await API.get(`/data/klines?symbol=${symbol}&interval=${interval}&limit=${limit}&offset=${offset}`);
    if (!res.data.length) {
      tableEl.innerHTML = '<div class="empty-state"><p>本地暂无数据，请先采集</p></div>';
      pagEl.innerHTML = '';
      return;
    }

    let html = `<div class="table-wrap"><table>
      <thead><tr><th>时间</th><th class="text-right">开盘</th><th class="text-right">最高</th><th class="text-right">最低</th><th class="text-right">收盘</th><th class="text-right">成交量</th><th>笔数</th></tr></thead><tbody>`;
    res.data.forEach(k => {
      const color = k.close >= k.open ? 'text-green' : 'text-red';
      html += `<tr>
        <td>${fmtTime(k.open_time)}</td>
        <td class="text-right">${fmtNum(k.open, 4)}</td>
        <td class="text-right">${fmtNum(k.high, 4)}</td>
        <td class="text-right">${fmtNum(k.low, 4)}</td>
        <td class="text-right ${color}">${fmtNum(k.close, 4)}</td>
        <td class="text-right">${fmtVol(k.volume)}</td>
        <td>${k.trades_count ?? '-'}</td>
      </tr>`;
    });
    html += '</tbody></table></div>';
    tableEl.innerHTML = html;

    // 分页
    const totalPages = Math.ceil(res.total / limit);
    const currentPage = Math.floor(offset / limit) + 1;
    pagEl.innerHTML = `
      <button ${currentPage <= 1 ? 'disabled' : ''} onclick="loadKlineTable('${symbol}','${interval}',${offset - limit})">上一页</button>
      <span class="page-info">${currentPage} / ${totalPages}  (共 ${res.total} 条)</span>
      <button ${currentPage >= totalPages ? 'disabled' : ''} onclick="loadKlineTable('${symbol}','${interval}',${offset + limit})">下一页</button>`;
  } catch {
    tableEl.innerHTML = '<p class="text-muted">加载失败</p>';
  }
}

function exportKlines() {
  const symbol = $('#kSymbol').value.trim().toUpperCase();
  const interval = $('#kInterval').value;
  if (!symbol) return toast('请输入交易对', 'error');
  window.open(`/api/export/klines?symbol=${symbol}&interval=${interval}`, '_blank');
}


// ═══════════════════════════════════════════════
//             成交数据
// ═══════════════════════════════════════════════

async function renderTrades(container) {
  const now = Date.now();
  container.innerHTML = `
    <div class="form-row">
      <div class="form-group">
        <label>交易对</label>
        <input type="text" id="tSymbol" value="BTCUSDT" style="width:140px">
      </div>
      <div class="form-group">
        <label>开始日期</label>
        <input type="date" id="tStart" value="${toDateInputValue(now - 3600_000)}">
      </div>
      <div class="form-group">
        <label>结束日期</label>
        <input type="date" id="tEnd" value="${toDateInputValue(now)}">
      </div>
      <button class="btn btn-primary" onclick="fetchTrades()">
        <span class="material-symbols-rounded">download</span> 采集数据
      </button>
      <button class="btn btn-secondary" onclick="loadTradesTable()">
        <span class="material-symbols-rounded">refresh</span> 刷新表格
      </button>
      <button class="btn btn-secondary" onclick="exportTrades()">
        <span class="material-symbols-rounded">file_download</span> 导出CSV
      </button>
    </div>

    <div class="card">
      <div class="card-title">
        <span class="material-symbols-rounded">swap_vert</span>
        归集成交记录
      </div>
      <div id="tradesTable"></div>
      <div class="pagination" id="tradesPagination"></div>
    </div>
  `;

  loadTradesTable();
}

async function fetchTrades() {
  const symbol = $('#tSymbol').value.trim().toUpperCase();
  const start_time = fromDateInput($('#tStart').value);
  const end_time = fromDateInput($('#tEnd').value) + 86400_000;
  if (!symbol) return toast('请输入交易对', 'error');
  try {
    const r = await API.post('/fetch/trades', { symbol, start_time, end_time });
    toast(`成交采集任务已启动 (ID: ${r.task_id})`, 'success');
    pollTask(r.task_id, () => loadTradesTable());
  } catch (e) { toast('请求失败: ' + e.message, 'error'); }
}

async function loadTradesTable(offset = 0) {
  const symbol = ($('#tSymbol')?.value || 'BTCUSDT').trim().toUpperCase();
  const tableEl = $('#tradesTable');
  const pagEl = $('#tradesPagination');
  if (!tableEl) return;

  const limit = 50;
  try {
    const res = await API.get(`/data/trades?symbol=${symbol}&limit=${limit}&offset=${offset}`);
    if (!res.data.length) {
      tableEl.innerHTML = '<div class="empty-state"><p>暂无本地成交数据</p></div>';
      pagEl.innerHTML = '';
      return;
    }

    let html = `<div class="table-wrap"><table>
      <thead><tr><th>归集ID</th><th>时间</th><th class="text-right">价格</th><th class="text-right">数量</th><th>方向</th></tr></thead><tbody>`;
    res.data.forEach(t => {
      const side = t.is_buyer_maker ? '卖出' : '买入';
      const cls = t.is_buyer_maker ? 'text-red' : 'text-green';
      html += `<tr>
        <td>${t.agg_trade_id}</td>
        <td>${fmtTime(t.timestamp)}</td>
        <td class="text-right">${fmtNum(t.price, 4)}</td>
        <td class="text-right">${fmtNum(t.quantity, 6)}</td>
        <td class="${cls}">${side}</td>
      </tr>`;
    });
    html += '</tbody></table></div>';
    tableEl.innerHTML = html;

    const totalPages = Math.ceil(res.total / limit);
    const currentPage = Math.floor(offset / limit) + 1;
    pagEl.innerHTML = `
      <button ${currentPage <= 1 ? 'disabled' : ''} onclick="loadTradesTable(${offset - limit})">上一页</button>
      <span class="page-info">${currentPage} / ${totalPages}  (共 ${res.total} 条)</span>
      <button ${currentPage >= totalPages ? 'disabled' : ''} onclick="loadTradesTable(${offset + limit})">下一页</button>`;
  } catch {
    tableEl.innerHTML = '<p class="text-muted">加载失败</p>';
  }
}

function exportTrades() {
  const symbol = $('#tSymbol').value.trim().toUpperCase();
  if (!symbol) return toast('请输入交易对', 'error');
  window.open(`/api/export/trades?symbol=${symbol}`, '_blank');
}


// ═══════════════════════════════════════════════
//             深度数据
// ═══════════════════════════════════════════════

async function renderDepth(container) {
  container.innerHTML = `
    <div class="form-row">
      <div class="form-group">
        <label>交易对</label>
        <input type="text" id="dSymbol" value="BTCUSDT" style="width:140px">
      </div>
      <div class="form-group">
        <label>档位数</label>
        <select id="dLimit" style="width:100px">
          <option value="20">20 档</option>
          <option value="50">50 档</option>
          <option value="100">100 档</option>
          <option value="500">500 档</option>
          <option value="1000" selected>1000 档</option>
        </select>
      </div>
      <button class="btn btn-primary" onclick="fetchDepth()">
        <span class="material-symbols-rounded">download</span> 抓取快照
      </button>
      <button class="btn btn-secondary" onclick="loadDepthView()">
        <span class="material-symbols-rounded">refresh</span> 加载最新
      </button>
    </div>

    <div class="card">
      <div class="card-title">
        <span class="material-symbols-rounded">menu_book</span>
        订单簿深度
      </div>
      <div id="depthView"></div>
    </div>
  `;

  loadDepthView();
}

async function fetchDepth() {
  const symbol = $('#dSymbol').value.trim().toUpperCase();
  const limit = parseInt($('#dLimit').value);
  if (!symbol) return toast('请输入交易对', 'error');
  try {
    const r = await API.post('/fetch/depth', { symbol, limit });
    toast(`深度快照任务已启动 (ID: ${r.task_id})`, 'success');
    pollTask(r.task_id, () => loadDepthView());
  } catch (e) { toast('请求失败: ' + e.message, 'error'); }
}

async function loadDepthView() {
  const symbol = ($('#dSymbol')?.value || 'BTCUSDT').trim().toUpperCase();
  const el = $('#depthView');
  if (!el) return;

  try {
    let data;
    try {
      data = await API.get(`/data/depth?symbol=${symbol}`);
    } catch (err) {
      // 404 表示尚未抓取过，显示引导提示
      el.innerHTML = '<div class="empty-state"><span class="material-symbols-rounded">menu_book</span><p>暂无深度数据，请点击上方「抓取快照」获取</p></div>';
      return;
    }
    const bids = (data.bids || []).slice(0, 25);
    const asks = (data.asks || []).slice(0, 25);

    if (!bids.length && !asks.length) {
      el.innerHTML = '<div class="empty-state"><p>深度数据为空</p></div>';
      return;
    }

    const maxBidQty = Math.max(...bids.map(b => parseFloat(b[1])));
    const maxAskQty = Math.max(...asks.map(a => parseFloat(a[1])));

    let html = `<p class="text-muted" style="margin-bottom:12px;font-size:.8rem">快照时间: ${fmtTime(data.timestamp)} | Update ID: ${data.last_update_id}</p>`;
    html += '<div class="depth-visual">';

    // 买盘
    html += '<div class="depth-side"><div style="padding:6px 14px;font-weight:600;color:var(--green);font-size:.82rem">买盘 (Bids)</div>';
    bids.forEach(b => {
      const pct = (parseFloat(b[1]) / maxBidQty * 100).toFixed(1);
      html += `<div class="depth-row bid">
        <div class="bar" style="width:${pct}%"></div>
        <span class="price text-green">${fmtNum(parseFloat(b[0]), 2)}</span>
        <span class="qty">${fmtNum(parseFloat(b[1]), 6)}</span>
      </div>`;
    });
    html += '</div>';

    // 卖盘
    html += '<div class="depth-side"><div style="padding:6px 14px;font-weight:600;color:var(--red);font-size:.82rem">卖盘 (Asks)</div>';
    asks.forEach(a => {
      const pct = (parseFloat(a[1]) / maxAskQty * 100).toFixed(1);
      html += `<div class="depth-row ask">
        <div class="bar" style="width:${pct}%"></div>
        <span class="price text-red">${fmtNum(parseFloat(a[0]), 2)}</span>
        <span class="qty">${fmtNum(parseFloat(a[1]), 6)}</span>
      </div>`;
    });
    html += '</div></div>';

    el.innerHTML = html;
  } catch (e) {
    el.innerHTML = `<div class="empty-state"><p>加载失败: ${e.message}</p></div>`;
  }
}


// ═══════════════════════════════════════════════
//             市场概览
// ═══════════════════════════════════════════════

async function renderMarket(container) {
  container.innerHTML = `
    <div class="form-row">
      <button class="btn btn-primary" onclick="loadMarketPrices()">
        <span class="material-symbols-rounded">refresh</span> 刷新实时价格
      </button>
      <button class="btn btn-secondary" onclick="fetchAndSaveTicker()">
        <span class="material-symbols-rounded">save</span> 保存热门行情到数据库
      </button>
    </div>
    <div class="card">
      <div class="card-title">
        <span class="material-symbols-rounded">monitoring</span>
        实时价格（USDT交易对）
      </div>
      <div id="marketTable"></div>
    </div>
  `;
  loadMarketPrices();
}

async function loadMarketPrices() {
  const el = $('#marketTable');
  if (!el) return;
  el.innerHTML = '<div class="loading-overlay"><div class="loader"></div>加载实时行情…</div>';

  try {
    const prices = await API.get('/realtime/price');
    // 只显示 USDT 交易对
    const filtered = prices.filter(p => p.symbol.endsWith('USDT'))
                           .sort((a, b) => a.symbol.localeCompare(b.symbol))
                           .slice(0, 100);

    let html = `<div class="table-wrap"><table>
      <thead><tr><th>交易对</th><th class="text-right">最新价格</th></tr></thead><tbody>`;
    filtered.forEach(p => {
      html += `<tr>
        <td><strong>${p.symbol}</strong></td>
        <td class="text-right">${fmtNum(parseFloat(p.price), 4)}</td>
      </tr>`;
    });
    html += '</tbody></table></div>';
    el.innerHTML = html;
  } catch (e) {
    el.innerHTML = `<div class="empty-state"><p>加载失败: ${e.message}</p></div>`;
  }
}

async function fetchAndSaveTicker() {
  try {
    toast('正在保存行情数据…', 'info');
    const topSymbols = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT',
      'ADAUSDT', 'DOGEUSDT', 'AVAXUSDT', 'DOTUSDT', 'LINKUSDT'];
    for (const s of topSymbols) {
      await API.post('/fetch/ticker', { symbol: s });
    }
    toast('行情数据已保存', 'success');
  } catch (e) {
    toast('保存失败: ' + e.message, 'error');
  }
}


// ═══════════════════════════════════════════════
//             任务管理
// ═══════════════════════════════════════════════

async function renderTasks(container) {
  container.innerHTML = `
    <div class="form-row">
      <button class="btn btn-secondary" onclick="renderTasks($('#contentArea'))">
        <span class="material-symbols-rounded">refresh</span> 刷新
      </button>
    </div>
    <div class="card">
      <div class="card-title">
        <span class="material-symbols-rounded">task_alt</span>
        数据采集任务
      </div>
      <div id="tasksListFull"></div>
    </div>
  `;

  try {
    const tasks = await API.get('/tasks?limit=100');
    renderTasksTable(tasks, $('#tasksListFull'), false);
  } catch (e) {
    $('#tasksListFull').innerHTML = `<p class="text-muted">加载失败: ${e.message}</p>`;
  }
}

function renderTasksTable(tasks, el, compact = false) {
  if (!tasks || tasks.length === 0) {
    el.innerHTML = '<div class="empty-state"><span class="material-symbols-rounded">inbox</span><p>暂无任务</p></div>';
    return;
  }

  const typeLabels = { klines: 'K线', trades: '成交', depth: '深度' };
  let html = `<div class="table-wrap"><table>
    <thead><tr>
      <th>ID</th><th>交易对</th><th>类型</th><th>状态</th>
      ${compact ? '' : '<th>进度</th><th>详情</th><th>创建时间</th><th>操作</th>'}
    </tr></thead><tbody>`;

  tasks.forEach(t => {
    const badge = `badge-${t.status}`;
    html += `<tr>
      <td>${t.id}</td>
      <td><strong>${t.symbol}</strong></td>
      <td>${typeLabels[t.task_type] || t.task_type}</td>
      <td><span class="badge ${badge}">${t.status}</span></td>`;
    if (!compact) {
      html += `
      <td style="min-width:120px">
        <div class="progress-bar"><div class="fill" style="width:${t.progress || 0}%"></div></div>
        <span class="text-muted" style="font-size:.75rem">${(t.progress || 0).toFixed(0)}%  |  ${(t.records_fetched || 0).toLocaleString()} 条</span>
      </td>
      <td class="text-muted" style="max-width:200px;overflow:hidden;text-overflow:ellipsis">${t.message || '-'}</td>
      <td>${fmtTime(new Date(t.created_at).getTime())}</td>
      <td>
        ${t.status === 'running' ? `<button class="btn btn-danger btn-sm" onclick="cancelTask(${t.id})">取消</button>` : ''}
        ${t.status !== 'running' ? `<button class="btn btn-sm btn-secondary" onclick="deleteTask(${t.id})">删除</button>` : ''}
      </td>`;
    }
    html += '</tr>';
  });
  html += '</tbody></table></div>';
  el.innerHTML = html;
}

async function cancelTask(id) {
  try {
    await API.post(`/tasks/${id}/cancel`);
    toast('任务已取消', 'info');
    renderTasks($('#contentArea'));
  } catch (e) { toast('取消失败: ' + e.message, 'error'); }
}

async function deleteTask(id) {
  try {
    await API.del(`/tasks/${id}`);
    toast('任务已删除', 'info');
    renderTasks($('#contentArea'));
  } catch (e) { toast('删除失败: ' + e.message, 'error'); }
}


// ═══════════════════════════════════════════════
//             任务轮询
// ═══════════════════════════════════════════════

function pollTask(taskId, onComplete) {
  let attempt = 0;
  const poll = async () => {
    try {
      const t = await API.get(`/tasks/${taskId}`);
      if (t.status === 'completed') {
        toast(`任务 #${taskId} 完成: ${t.message}`, 'success');
        if (onComplete) onComplete();
        return;
      }
      if (t.status === 'failed') {
        toast(`任务 #${taskId} 失败: ${t.message}`, 'error');
        return;
      }
      attempt++;
      const delay = Math.min(1000 * Math.pow(1.5, attempt), 10000);
      setTimeout(poll, delay);
    } catch {
      attempt++;
      if (attempt < 30) setTimeout(poll, 3000);
    }
  };
  setTimeout(poll, 1000);
}


// ═══════════════════════════════════════════════
//             启动
// ═══════════════════════════════════════════════

document.addEventListener('DOMContentLoaded', () => {
  checkAPI();
  loadDBSize();
  setInterval(checkAPI, 30000);
  setInterval(loadDBSize, 60000);

  const page = location.hash.slice(1) || 'dashboard';
  navigate(page);
});
