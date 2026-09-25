import { FormEvent, ReactNode, useEffect, useMemo, useState } from "react";
import { Account, api } from "../api";
import { timeText } from "../format";

type ChainMeta = { id: string; name: string; kind: string; icon?: string };
type ExchangeMeta = { id: string; name: string; needs_passphrase: boolean; icon?: string };
type Modal = { type: "wallet" | "cex"; id: number | null } | null;

function hideBrokenIcon(e: { currentTarget: HTMLImageElement }) {
  e.currentTarget.style.display = "none";
}

function TinyIcon({ src }: { src?: string }) {
  if (!src) return null;
  return <img className="chain-icon" src={src} alt="" onError={hideBrokenIcon} />;
}

export default function Accounts() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [chains, setChains] = useState<ChainMeta[]>([]);
  const [exchanges, setExchanges] = useState<ExchangeMeta[]>([]);
  const [error, setError] = useState("");
  const [wallet, setWallet] = useState({ address: "", note: "", chains: ["eth"] as string[] });
  const [cex, setCex] = useState({ note: "", exchange: "binance", api_key: "" });
  const [modal, setModal] = useState<Modal>(null);
  const [formError, setFormError] = useState("");
  const [cexAck, setCexAck] = useState(false);

  async function load() {
    const [list, meta] = await Promise.all([api.accounts(), api.meta()]);
    setAccounts(list);
    setChains(meta.chains);
    setExchanges(meta.exchanges);
  }

  useEffect(() => {
    load().catch((err) => setError(err instanceof Error ? err.message : "加载失败"));
    const t = setInterval(() => load().catch(() => undefined), 8000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    if (!modal) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeModal();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [modal]);

  const evmChains = useMemo(() => chains.filter((c) => c.kind === "evm"), [chains]);
  const solChain = chains.find((c) => c.kind === "solana");
  const wallets = accounts.filter((a) => a.type === "wallet");
  const cexAccounts = accounts.filter((a) => a.type === "cex");
  const editing = modal?.id != null;

  function closeModal() {
    setModal(null);
    setFormError("");
    setCexAck(false);
  }

  function openAddWallet() {
    setWallet({ address: "", note: "", chains: ["eth"] });
    setFormError("");
    setModal({ type: "wallet", id: null });
  }

  function openEditWallet(a: Account) {
    setWallet({ address: a.address || "", note: a.note, chains: [...a.chains] });
    setFormError("");
    setModal({ type: "wallet", id: a.id });
  }

  function openAddCex() {
    setCex({ note: "", exchange: "binance", api_key: "" });
    setCexAck(false);
    setFormError("");
    setModal({ type: "cex", id: null });
  }

  function openEditCex(a: Account) {
    setCex({
      note: a.note,
      exchange: a.exchange || "binance",
      api_key: a.api_key || "",
    });
    setCexAck(false);
    setFormError("");
    setModal({ type: "cex", id: a.id });
  }

  function toggleChain(id: string, kind: string) {
    setWallet((cur) => {
      if (kind === "solana") return { ...cur, chains: cur.chains.includes(id) ? [] : [id] };
      const withoutSol = cur.chains.filter((cid) => cid !== "solana");
      const next = withoutSol.includes(id) ? withoutSol.filter((cid) => cid !== id) : [...withoutSol, id];
      return { ...cur, chains: next };
    });
  }

  async function saveWallet(e: FormEvent) {
    e.preventDefault();
    if (!wallet.chains.length) {
      setFormError("请至少选择一条链");
      return;
    }
    try {
      if (editing && modal) {
        await api.patchAccount(modal.id!, { note: wallet.note, chains: wallet.chains });
      } else {
        await api.addWallet({ address: wallet.address, chains: wallet.chains, note: wallet.note });
      }
      setWallet({ address: "", note: "", chains: ["eth"] });
      closeModal();
      await load();
      setError("");
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "保存失败");
    }
  }

  async function saveCex(e: FormEvent) {
    e.preventDefault();
    if (!cexAck) {
      setFormError("请先确认仅使用只读 API Key");
      return;
    }
    try {
      if (editing && modal) {
        await api.patchAccount(modal.id!, { note: cex.note, api_key: cex.api_key });
      } else {
        await api.addCex({ exchange: cex.exchange, api_key: cex.api_key, note: cex.note });
      }
      setCex({ note: "", exchange: "binance", api_key: "" });
      closeModal();
      await load();
      setError("");
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "保存失败");
    }
  }

  return (
    <div>
      {error && <div className="error-banner">{error}</div>}

      <div className="card">
        <div className="card-head">
          <h3>已配置钱包</h3>
          <button className="btn add" type="button" title="新增钱包" onClick={openAddWallet}>
            +
          </button>
        </div>
        <AccountTable
          rows={wallets}
          kind="wallet"
          empty="还没有钱包。"
          onEdit={openEditWallet}
          onDelete={async (id) => {
            if (confirm("删除该钱包及其流水？")) {
              await api.deleteAccount(id);
              await load();
            }
          }}
          extra={(a) => (
            <div className="chain-badges">
              {(a.chain_meta || []).map((c) => (
                <span className="chain-badge" key={c.id}>
                  <TinyIcon src={c.icon} />
                  {c.name}
                </span>
              ))}
            </div>
          )}
        />
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <div className="card-head">
          <h3>已配置交易所</h3>
          <button className="btn add" type="button" title="新增交易所" onClick={openAddCex}>
            +
          </button>
        </div>
        <AccountTable
          rows={cexAccounts}
          kind="cex"
          empty="还没有交易所账号。"
          onEdit={openEditCex}
          onDelete={async (id) => {
            if (confirm("删除该交易所账号及其流水？")) {
              await api.deleteAccount(id);
              await load();
            }
          }}
          extra={(a) => {
            const x = exchanges.find((item) => item.id === a.exchange);
            return (
              <span className="chain-badge">
                <TinyIcon src={x?.icon} />
                {x?.name || a.exchange?.toUpperCase()}
              </span>
            );
          }}
        />
      </div>

      {modal && (
        <div
          className="modal-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) closeModal();
          }}
        >
          <div className="modal" role="dialog" aria-modal="true">
            {modal.type === "wallet" ? (
              <form onSubmit={saveWallet}>
                <div className="modal-head">
                  <h3>{editing ? "编辑钱包" : "新增钱包"}</h3>
                  <button className="btn" type="button" onClick={closeModal}>
                    关闭
                  </button>
                </div>
                {formError && <div className="error-banner">{formError}</div>}
                <div className="field">
                  <label>地址</label>
                  <input
                    className="mono"
                    value={wallet.address}
                    onChange={(e) => setWallet({ ...wallet, address: e.target.value })}
                    required
                    readOnly={editing}
                    autoFocus={!editing}
                  />
                </div>
                <div className="field">
                  <label>EVM 链（可多选）</label>
                  <div className="chain-picks">
                    {evmChains.map((c) => (
                      <button
                        type="button"
                        key={c.id}
                        className={`chain-chip ${wallet.chains.includes(c.id) ? "on" : ""}`}
                        onClick={() => toggleChain(c.id, "evm")}
                      >
                        <TinyIcon src={c.icon} />
                        {c.name}
                      </button>
                    ))}
                  </div>
                </div>
                {solChain && (
                  <div className="field">
                    <label>Solana（与 EVM 分开添加）</label>
                    <div className="chain-picks">
                      <button
                        type="button"
                        className={`chain-chip ${wallet.chains.includes(solChain.id) ? "on" : ""}`}
                        onClick={() => toggleChain(solChain.id, "solana")}
                      >
                        <TinyIcon src={solChain.icon} />
                        {solChain.name}
                      </button>
                    </div>
                  </div>
                )}
                <div className="field">
                  <label>备注（可选）</label>
                  <input
                    value={wallet.note}
                    onChange={(e) => setWallet({ ...wallet, note: e.target.value })}
                    placeholder="给自己看的备注"
                    autoFocus={editing}
                  />
                </div>
                <div className="modal-actions">
                  <button className="btn" type="button" onClick={closeModal}>
                    取消
                  </button>
                  <button className="btn primary" type="submit">
                    {editing ? "保存修改" : "保存钱包"}
                  </button>
                </div>
              </form>
            ) : (
              <form onSubmit={saveCex}>
                <div className="modal-head">
                  <h3>{editing ? "编辑交易所" : "新增交易所"}</h3>
                  <button className="btn" type="button" onClick={closeModal}>
                    关闭
                  </button>
                </div>
                {formError && <div className="error-banner">{formError}</div>}
                <div className="risk-banner">
                  <strong>风险提示</strong>
                  请仅使用<strong>只读</strong> API Key，并关闭提现、划转和交易权限。带权限的密钥一旦泄露或误配，可能导致资金损失。本应用把密钥加密存在本机，仍建议最小权限。
                </div>
                <div className="field">
                  <label>交易所</label>
                  <div className="chain-picks">
                    {exchanges.map((x) => (
                      <button
                        type="button"
                        key={x.id}
                        className={`chain-chip ${cex.exchange === x.id ? "on" : ""}`}
                        onClick={() => !editing && setCex({ ...cex, exchange: x.id })}
                        disabled={editing}
                      >
                        <TinyIcon src={x.icon} />
                        {x.name}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="field">
                  <label>API</label>
                  <input
                    className="mono"
                    value={cex.api_key}
                    onChange={(e) => setCex({ ...cex, api_key: e.target.value })}
                    required
                    autoFocus
                    placeholder="只读 API Key"
                    autoComplete="off"
                    spellCheck={false}
                  />
                </div>
                <div className="field">
                  <label>备注（可选）</label>
                  <input
                    value={cex.note}
                    onChange={(e) => setCex({ ...cex, note: e.target.value })}
                    placeholder="给自己看的备注"
                  />
                </div>
                <label className="risk-ack">
                  <input type="checkbox" checked={cexAck} onChange={(e) => setCexAck(e.target.checked)} />
                  我确认这是只读账号，未开通提现权限
                </label>
                <div className="modal-actions">
                  <button className="btn" type="button" onClick={closeModal}>
                    取消
                  </button>
                  <button className="btn primary" type="submit" disabled={!cexAck}>
                    {editing ? "保存修改" : "保存交易所"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function maskApi(value: string) {
  const v = value.trim();
  if (!v) return "";
  if (v.length <= 6) return `${v.slice(0, 1)}******${v.slice(-1)}`;
  return `${v.slice(0, 2)}******${v.slice(-4)}`;
}

function EyeIcon({ off }: { off?: boolean }) {
  if (off) {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M3 3l18 18" />
        <path d="M10.6 10.7a2 2 0 002.8 2.8" />
        <path d="M9.9 5.1A11 11 0 0121 12c-.7 1.3-1.6 2.5-2.7 3.5" />
        <path d="M6.1 6.1C4.4 7.4 3 9.1 2 12c1.6 4.2 5.4 7 10 7 1.6 0 3.1-.4 4.5-1" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

function ApiCell({ value }: { value: string }) {
  const [open, setOpen] = useState(false);
  if (!value) return <span className="muted">—</span>;
  return (
    <div className="api-box">
      <span className={`api-text mono ${open ? "open" : "collapsed"}`}>{open ? value : maskApi(value)}</span>
      <button type="button" className="api-toggle" title={open ? "收起" : "展开"} onClick={() => setOpen((v) => !v)}>
        <EyeIcon off={open} />
      </button>
    </div>
  );
}

function AccountTable({
  rows,
  kind,
  empty,
  extra,
  onEdit,
  onDelete,
}: {
  rows: Account[];
  kind: "wallet" | "cex";
  empty: string;
  extra: (a: Account) => ReactNode;
  onEdit: (a: Account) => void;
  onDelete: (id: number) => void;
}) {
  return (
    <>
      <table>
        <thead>
          <tr>
            <th>序号</th>
            <th>备注</th>
            {kind === "cex" && <th className="api-cell">API</th>}
            <th>{kind === "wallet" ? "地址 / 链" : "交易所"}</th>
            <th>同步</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((a) => (
            <tr key={a.id}>
              <td className="seq mono">#{String(a.seq).padStart(2, "0")}</td>
              <td>{a.note ? a.note : <span className="muted">—</span>}</td>
              {kind === "cex" && (
                <td className="api-cell">
                  <ApiCell value={a.api_key || ""} />
                </td>
              )}
              <td>
                {kind === "wallet" && <div className="mono muted">{a.address}</div>}
                {extra(a)}
              </td>
              <td>
                <span className={`tag ${a.sync_status === "ok" ? "ok" : a.sync_status === "error" ? "error" : a.sync_status === "running" ? "run" : ""}`}>
                  {a.sync_status}
                </span>
                <div className="muted">{timeText(a.last_sync_at)}</div>
                {a.last_error && <div className="muted">{a.last_error}</div>}
              </td>
              <td>
                <div className="row">
                  <button className="btn" type="button" onClick={() => onEdit(a)}>
                    编辑
                  </button>
                  <button className="btn" type="button" onClick={() => api.syncOne(a.id)}>
                    同步
                  </button>
                  <button className="btn danger" type="button" onClick={() => onDelete(a.id)}>
                    删除
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <div className="empty">{empty}</div>}
    </>
  );
}
