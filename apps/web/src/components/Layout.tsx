import { NavLink, Outlet, useLocation } from "react-router-dom";

const LINKS = [
  { to: "/", label: "总览" },
  { to: "/tokens", label: "资产" },
  { to: "/ledger", label: "流水" },
  { to: "/accounts", label: "账户" },
  { to: "/settings", label: "设置" },
];

const TITLES: Record<string, { title: string; sub: string }> = {
  "/": { title: "总览", sub: "组合市值、盈亏时序与同步状态" },
  "/tokens": { title: "资产", sub: "按 Token 查看持仓、成本与盈亏" },
  "/ledger": { title: "流水", sub: "成交、出入金、转账与空投" },
  "/accounts": { title: "账户", sub: "钱包地址与交易所只读密钥" },
  "/settings": { title: "设置", sub: "价格源、浏览器 API 与成本算法" },
};

export default function Layout() {
  const loc = useLocation();
  const key = loc.pathname.startsWith("/tokens/") ? "/tokens" : loc.pathname;
  const meta = TITLES[key] || { title: "交易之路", sub: "" };

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-kicker">Ledger</div>
          <h1>交易之路</h1>
          <p>本机账本</p>
        </div>
        <nav className="nav">
          {LINKS.map((link) => (
            <NavLink key={link.to} to={link.to} end={link.to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>
              {link.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="main">
        <div className="topbar">
          <div>
            <h2>{meta.title}</h2>
            <div className="sub">{meta.sub}</div>
          </div>
        </div>
        <Outlet />
      </main>
    </div>
  );
}
