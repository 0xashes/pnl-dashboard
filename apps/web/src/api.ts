export type Account = {
  id: number;
  seq: number;
  type: string;
  note: string;
  name: string;
  chain: string | null;
  chains: string[];
  chain_meta: { id: string; name: string; kind: string; icon?: string }[];
  address: string | null;
  exchange: string | null;
  has_credentials: boolean;
  api_key?: string;
  api_key_hint?: string;
  sync_status: string;
  last_sync_at: string | null;
  last_error: string | null;
  last_event_count: number;
};

export type TokenRow = {
  symbol: string;
  qty: number;
  avg_cost: number;
  price: number;
  market_value: number;
  cost_basis: number;
  realized: number;
  unrealized: number;
  total_pnl: number;
  return_pct: number | null;
  price_missing: boolean;
  trade_count: number;
  win_rate: number | null;
  avg_hold_days: number | null;
};

export type Overview = {
  market_value: number;
  cost_basis: number;
  realized: number;
  unrealized: number;
  total_pnl: number;
  pnl_today: number;
  return_pct: number | null;
  last_sync_at: string | null;
  account_count: number;
  event_count: number;
  token_count: number;
  allocation: { symbol: string; value: number }[];
  equity_curve: { day: string; value: number; equity: number; realized: number }[];
  tokens: TokenRow[];
  cost_method: string;
  syncing: boolean;
};

export type LedgerItem = {
  id: number;
  ts: string;
  type: string;
  symbol: string;
  amount: number;
  direction: string;
  quote_symbol: string | null;
  quote_amount: number | null;
  fee_symbol: string | null;
  fee_amount: number | null;
  counterparty: string | null;
  tx_hash: string | null;
  chain: string | null;
  is_internal: boolean;
  source: string;
  account_id: number;
  account_name: string;
};

export type Settings = {
  etherscan_api_key: string;
  helius_api_key: string;
  coingecko_api_key: string;
  birdeye_api_key: string;
  cost_method: string;
  quote_currency: string;
  watch_symbols: string;
  has_etherscan: boolean;
  has_helius: boolean;
  has_coingecko: boolean;
  has_birdeye: boolean;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const body = await res.json();
      message = body.detail || body.message || JSON.stringify(body);
    } catch {
      message = await res.text();
    }
    throw new Error(message);
  }
  return res.json();
}

export const api = {
  overview: () => request<Overview>("/api/overview"),
  tokens: () => request<{ tokens: TokenRow[] }>("/api/tokens"),
  token: (symbol: string) =>
    request<{
      token: TokenRow;
      series: {
        day: string;
        qty: number;
        price: number;
        value: number;
        cost: number;
        unrealized: number;
        realized: number;
        total: number;
      }[];
      max_drawdown: number | null;
      cost_method: string;
    }>(`/api/tokens/${encodeURIComponent(symbol)}`),
  ledger: (params: Record<string, string | number | undefined> = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") q.set(k, String(v));
    });
    return request<{ total: number; items: LedgerItem[] }>(`/api/ledger?${q.toString()}`);
  },
  accounts: () => request<Account[]>("/api/accounts"),
  meta: () =>
    request<{
      chains: { id: string; name: string; kind: string; native_symbol: string; icon?: string }[];
      exchanges: { id: string; name: string; needs_passphrase: boolean; icon?: string }[];
    }>("/api/accounts/meta"),
  addWallet: (body: { address: string; chains: string[]; note?: string }) =>
    request<Account>("/api/accounts/wallet", { method: "POST", body: JSON.stringify(body) }),
  addCex: (body: { exchange: string; api_key: string; note?: string }) =>
    request<Account>("/api/accounts/cex", { method: "POST", body: JSON.stringify(body) }),
  patchAccount: (id: number, body: { note?: string; chains?: string[]; api_key?: string }) =>
    request<Account>(`/api/accounts/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteAccount: (id: number) => request<{ ok: boolean }>(`/api/accounts/${id}`, { method: "DELETE" }),
  syncAll: () => request<{ ok: boolean; message: string }>("/api/sync/all", { method: "POST" }),
  syncOne: (id: number) => request<{ ok: boolean; message: string }>(`/api/sync/${id}`, { method: "POST" }),
  syncStatus: () =>
    request<{
      syncing: boolean;
      accounts: { account_id: number; status: string; last_sync_at: string | null; last_error: string | null }[];
    }>("/api/sync/status"),
  settings: () => request<Settings>("/api/settings"),
  saveSettings: (body: Partial<Settings>) => request<Settings>("/api/settings", { method: "PUT", body: JSON.stringify(body) }),
};
