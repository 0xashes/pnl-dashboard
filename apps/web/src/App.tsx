import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Overview from "./pages/Overview";
import Tokens from "./pages/Tokens";
import TokenDetail from "./pages/TokenDetail";
import Ledger from "./pages/Ledger";
import Accounts from "./pages/Accounts";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Overview />} />
        <Route path="/tokens" element={<Tokens />} />
        <Route path="/tokens/:symbol" element={<TokenDetail />} />
        <Route path="/ledger" element={<Ledger />} />
        <Route path="/accounts" element={<Accounts />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
