import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, TokenRow } from "../api";
import { money, pct, pnlClass, qty } from "../format";

export default function Tokens() {
  const [rows, setRows] = useState<TokenRow[]>([]);
  const [error, setError] = useState("");
  const nav = useNavigate();

  useEffect(() => {
    api
      .tokens()
      .then((d) => setRows(d.tokens))
      .catch((err) => setError(err instanceof Error ? err.message : "加载失败"));
  }, []);

  return (
    <div className="card">
      {error && <div className="error-banner">{error}</div>}
      <table>
        <thead>
          <tr>
            <th>资产</th>
            <th>数量</th>
            <th>均价</th>
            <th>现价</th>
            <th>市值</th>
            <th>成本</th>
            <th>未实现</th>
            <th>已实现</th>
            <th>总盈亏</th>
            <th>收益率</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((t) => (
            <tr key={t.symbol} className="clickable" onClick={() => nav(`/tokens/${t.symbol}`)}>
              <td className="mono">
                {t.symbol} {t.price_missing && <span className="tag">缺价格</span>}
              </td>
              <td className="mono">{qty(t.qty)}</td>
              <td className="mono">{money(t.avg_cost)}</td>
              <td className="mono">{money(t.price)}</td>
              <td className="mono">{money(t.market_value)}</td>
              <td className="mono">{money(t.cost_basis)}</td>
              <td className={`mono ${pnlClass(t.unrealized)}`}>{money(t.unrealized)}</td>
              <td className={`mono ${pnlClass(t.realized)}`}>{money(t.realized)}</td>
              <td className={`mono ${pnlClass(t.total_pnl)}`}>{money(t.total_pnl)}</td>
              <td className={`mono ${pnlClass(t.return_pct || 0)}`}>{pct(t.return_pct)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <div className="empty">暂无资产。同步账户后会按 Token 汇总。</div>}
    </div>
  );
}
