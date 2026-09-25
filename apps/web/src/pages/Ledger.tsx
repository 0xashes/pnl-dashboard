import { useEffect, useState } from "react";
import { api, LedgerItem } from "../api";
import { qty, timeText, TYPE_LABEL } from "../format";

export default function Ledger() {
  const [items, setItems] = useState<LedgerItem[]>([]);
  const [total, setTotal] = useState(0);
  const [symbol, setSymbol] = useState("");
  const [type, setType] = useState("");
  const [error, setError] = useState("");

  async function load() {
    try {
      const data = await api.ledger({ symbol: symbol || undefined, type: type || undefined, limit: 300 });
      setItems(data.items);
      setTotal(data.total);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <div>
      <div className="row" style={{ marginBottom: 14 }}>
        <div className="field" style={{ margin: 0 }}>
          <input placeholder="按资产筛选，如 BTC" value={symbol} onChange={(e) => setSymbol(e.target.value)} />
        </div>
        <div className="field" style={{ margin: 0 }}>
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">全部类型</option>
            {Object.entries(TYPE_LABEL).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
        <button className="btn" onClick={load}>
          筛选
        </button>
        <span className="muted">共 {total} 条</span>
      </div>
      {error && <div className="error-banner">{error}</div>}
      <div className="card">
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>账户</th>
              <th>类型</th>
              <th>资产</th>
              <th>数量</th>
              <th>报价</th>
              <th>哈希 / 对手方</th>
            </tr>
          </thead>
          <tbody>
            {items.map((row) => (
              <tr key={row.id}>
                <td className="mono">{timeText(row.ts)}</td>
                <td>{row.account_name}</td>
                <td>
                  {TYPE_LABEL[row.type] || row.type}
                  {row.is_internal && <span className="badge-internal"> 内部</span>}
                </td>
                <td className="mono">{row.symbol}</td>
                <td className={`mono ${row.direction === "in" ? "up" : "down"}`}>
                  {row.direction === "in" ? "+" : "-"}
                  {qty(row.amount)}
                </td>
                <td className="mono">
                  {row.quote_amount != null ? `${qty(row.quote_amount)} ${row.quote_symbol || ""}` : "—"}
                </td>
                <td className="mono muted">{row.tx_hash || row.counterparty || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!items.length && <div className="empty">还没有流水。</div>}
      </div>
    </div>
  );
}
