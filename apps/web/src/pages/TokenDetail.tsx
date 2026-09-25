import { useEffect, useMemo, useState } from "react";
import ReactECharts from "echarts-for-react";
import { useParams } from "react-router-dom";
import { api, LedgerItem, TokenRow } from "../api";
import { money, pct, pnlClass, qty, timeText, TYPE_LABEL } from "../format";

export default function TokenDetail() {
  const { symbol = "" } = useParams();
  const [token, setToken] = useState<TokenRow | null>(null);
  const [series, setSeries] = useState<{ day: string; value: number; total: number; price: number }[]>([]);
  const [dd, setDd] = useState<number | null>(null);
  const [ledger, setLedger] = useState<LedgerItem[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.token(symbol), api.ledger({ symbol, limit: 200 })])
      .then(([detail, flow]) => {
        setToken(detail.token);
        setSeries(detail.series);
        setDd(detail.max_drawdown);
        setLedger(flow.items);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "加载失败"));
  }, [symbol]);

  const option = useMemo(
    () => ({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#101218", borderColor: "#242833", textStyle: { color: "#eceef2" } },
      legend: { data: ["市值", "累计盈亏"], textStyle: { color: "#8b929e", fontSize: 11 }, itemWidth: 12, itemHeight: 2 },
      grid: { left: 48, right: 16, top: 32, bottom: 28 },
      xAxis: {
        type: "category",
        data: series.map((x) => x.day),
        axisTick: { show: false },
        axisLabel: { color: "#8b929e", fontSize: 10 },
        axisLine: { lineStyle: { color: "#242833" } },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: "#1c2028" } },
        axisLine: { show: false },
        axisLabel: { color: "#8b929e", fontSize: 10 },
      },
      series: [
        { name: "市值", type: "line", showSymbol: false, data: series.map((x) => x.value), lineStyle: { color: "#eceef2", width: 1.5 } },
        { name: "累计盈亏", type: "line", showSymbol: false, data: series.map((x) => x.total), lineStyle: { color: "#3dff8a", width: 1.5, type: "dashed" } },
      ],
    }),
    [series]
  );

  if (error) return <div className="error-banner">{error}</div>;
  if (!token) return <div className="empty">加载中…</div>;

  return (
    <div>
      <div className="grid stats">
        <Box label="持仓" value={qty(token.qty)} />
        <Box label="市值" value={money(token.market_value)} />
        <Box label="总盈亏" value={money(token.total_pnl)} cls={pnlClass(token.total_pnl)} sub={pct(token.return_pct)} />
        <Box label="最大回撤" value={dd == null ? "—" : pct(dd)} cls={dd && dd < 0 ? "down" : ""} />
      </div>
      <div className="card" style={{ marginTop: 24 }}>
        <h3>{symbol} 时序</h3>
        {series.length ? <ReactECharts option={option} style={{ height: 340 }} /> : <div className="empty">暂无快照</div>}
      </div>
      <div className="grid two" style={{ marginTop: 24 }}>
        <div className="card">
          <h3>统计</h3>
          <table>
            <tbody>
              <tr><td>均价</td><td className="mono">{money(token.avg_cost)}</td></tr>
              <tr><td>现价</td><td className="mono">{money(token.price)} {token.price_missing && <span className="tag">缺失</span>}</td></tr>
              <tr><td>成本</td><td className="mono">{money(token.cost_basis)}</td></tr>
              <tr><td>未实现</td><td className={`mono ${pnlClass(token.unrealized)}`}>{money(token.unrealized)}</td></tr>
              <tr><td>已实现</td><td className={`mono ${pnlClass(token.realized)}`}>{money(token.realized)}</td></tr>
              <tr><td>成交次数</td><td className="mono">{token.trade_count}</td></tr>
              <tr><td>胜率</td><td className="mono">{pct(token.win_rate)}</td></tr>
              <tr><td>平均持有天数</td><td className="mono">{token.avg_hold_days == null ? "—" : token.avg_hold_days.toFixed(1)}</td></tr>
            </tbody>
          </table>
        </div>
        <div className="card">
          <h3>相关流水</h3>
          <table>
            <thead>
              <tr>
                <th>时间</th>
                <th>类型</th>
                <th>数量</th>
              </tr>
            </thead>
            <tbody>
              {ledger.slice(0, 12).map((row) => (
                <tr key={row.id}>
                  <td className="mono">{timeText(row.ts)}</td>
                  <td>
                    {TYPE_LABEL[row.type] || row.type}
                    {row.is_internal && <span className="badge-internal"> 内部</span>}
                  </td>
                  <td className={`mono ${row.direction === "in" ? "up" : "down"}`}>
                    {row.direction === "in" ? "+" : "-"}
                    {qty(row.amount)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function Box({ label, value, sub, cls }: { label: string; value: string; sub?: string; cls?: string }) {
  return (
    <div className="card">
      <div className="stat-label">{label}</div>
      <div className={`stat-value mono ${cls || ""}`}>{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  );
}
