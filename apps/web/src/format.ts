export function money(n: number | null | undefined, digits = 2) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const abs = Math.abs(n);
  const sign = n < 0 ? "-" : "";
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  return `${sign}$${abs.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export function qty(n: number | null | undefined) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const digits = Math.abs(n) >= 100 ? 2 : Math.abs(n) >= 1 ? 4 : 6;
  return n.toLocaleString("en-US", { maximumFractionDigits: digits });
}

export function pct(n: number | null | undefined) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return `${(n * 100).toFixed(2)}%`;
}

export function pnlClass(n: number | null | undefined) {
  if (!n) return "";
  return n > 0 ? "up" : n < 0 ? "down" : "";
}

export function timeText(value: string | null | undefined) {
  if (!value) return "尚未同步";
  const d = new Date(value.endsWith("Z") ? value : `${value}Z`);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("zh-CN", { hour12: false });
}

export const TYPE_LABEL: Record<string, string> = {
  trade_buy: "买入",
  trade_sell: "卖出",
  deposit: "充值",
  withdraw: "提现",
  transfer_in: "转入",
  transfer_out: "转出",
  airdrop: "空投",
  reward: "奖励",
  fee: "手续费",
  internal: "内部划转",
};
