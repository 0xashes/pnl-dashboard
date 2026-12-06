# PnL Dashboard (交易之路)

A local-only portfolio ledger for crypto wallets and centralized exchanges. It syncs deposits, withdrawals, transfers, and trades, then computes cost basis and profit and loss (average or FIFO) with a React dashboard.

The UI title is **交易之路**. The FastAPI app uses the same name. Everything is intended to run on your own machine and bind to `127.0.0.1`.

There are no screenshots in this repository yet.

## Features

- Add EVM and Solana wallet addresses, or exchange accounts, from the Accounts page
- Supported EVM chains: Ethereum, BNB Smart Chain, Arbitrum One, Base, OKT Chain, X Layer, and MemeCore
- Exchange adapters via [CCXT](https://github.com/ccxt/ccxt): Binance, OKX, Gate.io, Bitget, and HTX
- Wallet history: EVM chains through the Etherscan API v2; Solana through Helius (a Helius API key is required for useful Solana history)
- Exchange sync: balances, deposits, withdrawals, trades, and ledger entries when the exchange API allows it
- Marks likely internal transfers between your own accounts so they do not distort PnL
- Cost methods: moving average or FIFO
- Overview: market value, cost basis, realized and unrealized PnL, allocation, and an equity curve
- Token list and per-token detail, including a historical series and max drawdown
- Filterable ledger of fills, transfers, deposits, withdrawals, and airdrops
- Settings for optional data-source API keys, quote currency (USD or USDT), cost method, and extra CEX watch symbols
- CEX credentials are encrypted with a local Fernet key under `data/` and are not stored in the git tree
- Built-in pytest coverage for average cost, FIFO, zero-cost airdrops, and skipped internal transfers

## Tech stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn, SQLAlchemy, SQLite, CCXT, HTTPX, Pydantic, Cryptography
- **Frontend:** React 18, TypeScript, Vite 5, React Router, ECharts
- **Data:** SQLite database at `data/app.db` (WAL mode). USD prices are fetched from CoinGecko.

## Requirements

- Python 3.10 or later (the Windows launcher also accepts [uv](https://github.com/astral-sh/uv))
- Node.js with npm
- Optional, entered in the Settings page (not environment variables):
  - `etherscan_api_key` — EVM transaction history
  - `helius_api_key` — Solana transaction history
  - `coingecko_api_key` — CoinGecko rate limits / demo key
  - `birdeye_api_key` — stored in settings; not used by the current price or sync code

This project does not read a `.env` file. Runtime config lives in the local SQLite database and `data/.master.key`.

## Setup and run

### Windows

From the repository root:

```powershell
.\start.ps1
```

This creates `apps/api/.venv` if needed, installs backend and frontend dependencies, starts the API at [http://127.0.0.1:8000](http://127.0.0.1:8000), and the Vite dev server at [http://127.0.0.1:5173](http://127.0.0.1:5173) (it proxies `/api` to the backend). Ctrl+C stops both.

### macOS / Linux

Terminal 1 — API:

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 — UI:

```bash
cd apps/web
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Health check: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health).

### Tests

```bash
cd apps/api
source .venv/bin/activate   # or apps\api\.venv\Scripts\activate on Windows
pytest
```

## First-time use

1. Open the Settings page and, if you need chain or price data, paste the optional API keys. They are saved on disk, not in git.
2. On the Accounts page, add a wallet address (EVM addresses must be `0x` + 40 hex characters) and select chains, or add an exchange with a **read-only** API key. The current form submits `api_key` (and an optional note). The backend can also store `api_secret` and `passphrase` for exchanges that require them.
3. Click Sync. Overview, Tokens, and Ledger fill in after the job finishes.

Use exchange keys that cannot withdraw, transfer, or trade. The UI asks you to confirm this before saving a CEX account.

## Data and privacy

| Path | Purpose | In git? |
| --- | --- | --- |
| `data/app.db` | Accounts, encrypted CEX credentials, ledger, prices, PnL snapshots | No (gitignored) |
| `data/.master.key` | Fernet key used to encrypt CEX credentials | No (gitignored) |
| `data/.gitkeep` | Keeps the directory in the repo | Yes |

Do not commit `data/app.db`, `data/.master.key`, or a `.env` file if you create one locally. The API and Vite servers listen on `127.0.0.1` only.

## Project structure

```text
.
├── apps/
│   ├── api/                  # FastAPI backend
│   │   ├── app/
│   │   │   ├── adapters/     # CEX (CCXT), EVM (Etherscan), Solana (Helius)
│   │   │   ├── routers/      # accounts, settings, sync, overview/tokens/ledger
│   │   │   ├── services/     # ingest, matching, prices, PnL engine
│   │   │   ├── config.py     # data dir, DB path, 127.0.0.1:8000
│   │   │   ├── crypto.py     # local Fernet helpers
│   │   │   ├── chains.py     # chain and exchange catalog
│   │   │   └── main.py
│   │   ├── tests/            # PnL unit tests
│   │   └── requirements.txt
│   └── web/                  # Vite + React UI
│       └── src/pages/        # Overview, Tokens, Ledger, Accounts, Settings
├── data/                     # local SQLite and master key (ignored except .gitkeep)
└── start.ps1                 # Windows one-shot launcher
```

## License

MIT. See [LICENSE](LICENSE).

---

## 中文简介

这是一个跑在本机的加密货币盈亏看板（界面名「交易之路」）。你可以在「账户」里添加 EVM / Solana 钱包或交易所只读 API Key，同步流水后按移动平均或 FIFO 计算成本和盈亏，并在总览、资产、流水页查看。密钥和账本保存在本地 `data/` 目录，不进 Git。交易所请只用只读权限的 Key。可选的 Etherscan / Helius / CoinGecko Key 在「设置」里填写，不需要 `.env`。Windows 可用根目录的 `start.ps1`，其他系统分别启动 `apps/api` 与 `apps/web`。
