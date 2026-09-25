import { FormEvent, useEffect, useState } from "react";
import { api, Settings as SettingsType } from "../api";

export default function Settings() {
  const [form, setForm] = useState<SettingsType | null>(null);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .settings()
      .then(setForm)
      .catch((err) => setError(err instanceof Error ? err.message : "加载失败"));
  }, []);

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!form) return;
    try {
      const saved = await api.saveSettings(form);
      setForm(saved);
      setMsg("已保存");
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存失败");
    }
  }

  if (!form) return <div className="empty">{error || "加载中…"}</div>;

  return (
    <form className="card" onSubmit={save} style={{ maxWidth: 720 }}>
      {error && <div className="error-banner">{error}</div>}
      {msg && <div className="muted" style={{ marginBottom: 12 }}>{msg}</div>}
      <h3>数据源密钥（保存在本机 data 目录）</h3>
      <div className="grid form">
        <Field label={`Etherscan API Key${form.has_etherscan ? "（已配置）" : ""}`} value={form.etherscan_api_key} onChange={(v) => setForm({ ...form, etherscan_api_key: v })} />
        <Field label={`Helius API Key${form.has_helius ? "（已配置）" : ""}`} value={form.helius_api_key} onChange={(v) => setForm({ ...form, helius_api_key: v })} />
        <Field label="CoinGecko API Key" value={form.coingecko_api_key} onChange={(v) => setForm({ ...form, coingecko_api_key: v })} />
        <Field label="Birdeye API Key" value={form.birdeye_api_key} onChange={(v) => setForm({ ...form, birdeye_api_key: v })} />
      </div>
      <h3>计算</h3>
      <div className="grid form">
        <div className="field">
          <label>成本算法</label>
          <select value={form.cost_method} onChange={(e) => setForm({ ...form, cost_method: e.target.value })}>
            <option value="avg">移动平均</option>
            <option value="fifo">FIFO</option>
          </select>
        </div>
        <div className="field">
          <label>计价</label>
          <select value={form.quote_currency} onChange={(e) => setForm({ ...form, quote_currency: e.target.value })}>
            <option value="USD">USD</option>
            <option value="USDT">USDT</option>
          </select>
        </div>
      </div>
      <div className="field">
        <label>额外关注交易对基础资产（逗号分隔，帮助 CEX 拉取历史成交）</label>
        <input placeholder="BTC,ETH,SOL" value={form.watch_symbols} onChange={(e) => setForm({ ...form, watch_symbols: e.target.value })} />
      </div>
      <button className="btn primary" type="submit">
        保存设置
      </button>
    </form>
  );
}

function Field({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <div className="field">
      <label>{label}</label>
      <input value={value} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}
