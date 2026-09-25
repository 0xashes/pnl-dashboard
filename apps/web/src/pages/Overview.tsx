import { useEffect, useMemo, useState } from "react";
import ReactECharts from "echarts-for-react";
import { useNavigate } from "react-router-dom";
import { api, Overview as OverviewType } from "../api";
import { money, pct, pnlClass, qty, timeText } from "../format";

export default function Overview() {
  const [data, setData] = useState<OverviewType | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  async function load() {
    try {
      setData(await api.overview());
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    load();
    const t = setInterval(load, 8000);
    return () => clearInterval(t);
  }, []);

  const option = useMemo(() => {
    const curve = data?.equity_curve || [];
    return {
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#101218", borderColor: "#242833", textStyle: { color: "#eceef2" } },
      grid: { left: 48, right: 12, top: 16, bottom: 28 },
      xAxis: {
        type: "category",
        data: curve.map((x) => x.day),
        axisLine: { lineStyle: { color: "#242833", width: 1 } },
        axisTick: { show: false },
        axisLabel: { color: "#8b929e", fontSize: 10 },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: "#1c2028", width: 1, type: "solid" } },
        axisLine: { show: false },
        axisLabel: { color: "#8b929e", fontSize: 10 },
      },
      series: [
        {
          name: "权益",
          type: "line",
          showSymbol: false,
          data: curve.map((x) => x.equity),
          lineStyle: { color: "#3dff8a", width: 1.5 },
          areaStyle: { color: "rgba(61,255,138,0.06)" },
        },
      ],
    };
  }, [data]);

  const maxAlloc = Math.max(1, ...(data?.allocation || []).map((x) => x.value));

  async function syncAll() {
    setBusy(true);
    try {
      await api.syncAll();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "同步失败");
    } finally {
      setBusy(false);
    }
  }

  if (!data) {
    return <div className="empty">{error || "正在读取本机账本…"}</div>;
  }

  return (
    <div>
      {error && <div className="error-banner">{error}</div>}
      <div className="row" style={{ marginBottom: 16, justifyContent: "space-between" }}>
        <div className="muted">
          {data.syncing ? "正在同步…" : `上次同步 ${timeText(data.last_sync_at)}`} · {data.account_count} 个账户 · {data.event_count} 条流水 · 成本法 {data.cost_method === "fifo" ? "FIFO" : "均价"}
        </div>
        <button className="btn primary" onClick={syncAll} disabled={busy || data.syncing}>
          {busy || data.syncing ? "同步中" : "同步全部"}
        </button>
      </div>
      <div className="grid stats">
        <Stat label="净资产" value={money(data.market_value)} sub={`成本 ${money(data.cost_basis)}`} />
        <Stat label="总盈亏" value={money(data.total_pnl)} sub={pct(data.return_pct)} cls={pnlClass(data.total_pnl)} />
        <Stat label="未实现" value={money(data.unrealized)} cls={pnlClass(data.unrealized)} />
        <Stat label="已实现 / 今日" value={money(data.realized)} sub={`今日 ${money(data.pnl_today)}`} cls={pnlClass(data.realized)} />
      </div>
      <div className="grid two" style={{ marginTop: 24 }}>
        <div className="card">
          <h3>组合权益曲线</h3>
          {data.equity_curve.length ? <ReactECharts option={option} style={{ height: 300 }} /> : <div className="empty">同步账户后将生成时序</div>}
        </div>
        <div className="card">
          <h3>资产配置</h3>
          {data.allocation.length ? (
            <div className="bars">
              {data.allocation.map((x) => (
                <div className="bar-row" key={x.symbol}>
                  <span className="mono">{x.symbol}</span>
                  <div className="bar-track">
                    <div className="bar-fill" style={{ width: `${Math.max(2, (x.value / maxAlloc) * 100)}%` }} />
                  </div>
                  <span className="mono">{money(x.value)}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="empty">暂无持仓</div>
          )}
        </div>
      </div>
      <div className="card" style={{ marginTop: 24 }}>
        <h3>主要资产</h3>
        {data.tokens.length === 0 ? (
          <div className="empty">还没有流水。先去账户页添加钱包或交易所。</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>资产</th>
                <th>数量</th>
                <th>市值</th>
                <th>盈亏</th>
              </tr>
            </thead>
            <tbody>
              {data.tokens.slice(0, 8).map((t) => (
                <tr key={t.symbol} className="clickable" onClick={() => nav(`/tokens/${t.symbol}`)}>
                  <td className="mono">{t.symbol}</td>
                  <td className="mono">{qty(t.qty)}</td>
                  <td className="mono">{money(t.market_value)}</td>
                  <td className={`mono ${pnlClass(t.total_pnl)}`}>{money(t.total_pnl)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value, sub, cls }: { label: string; value: string; sub?: string; cls?: string }) {
  return (
    <div className="card">
      <div className="stat-label">{label}</div>
      <div className={`stat-value mono ${cls || ""}`}>{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  );
}
