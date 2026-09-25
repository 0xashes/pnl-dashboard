from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChainDef:
    id: str
    name: str
    kind: str
    chain_id: int | None
    native_symbol: str
    explorer_api_type: str
    explorer_api_url: str
    explorer_chainid: int | None
    rpc_url: str | None
    explorer_web: str | None


CHAIN_DEFS: list[ChainDef] = [
    ChainDef(
        id="eth",
        name="Ethereum",
        kind="evm",
        chain_id=1,
        native_symbol="ETH",
        explorer_api_type="etherscan_v2",
        explorer_api_url="https://api.etherscan.io/v2/api",
        explorer_chainid=1,
        rpc_url="https://eth.llamarpc.com",
        explorer_web="https://etherscan.io",
    ),
    ChainDef(
        id="bsc",
        name="BNB Smart Chain",
        kind="evm",
        chain_id=56,
        native_symbol="BNB",
        explorer_api_type="etherscan_v2",
        explorer_api_url="https://api.etherscan.io/v2/api",
        explorer_chainid=56,
        rpc_url="https://bsc-dataseed.binance.org",
        explorer_web="https://bscscan.com",
    ),
    ChainDef(
        id="arbitrum",
        name="Arbitrum One",
        kind="evm",
        chain_id=42161,
        native_symbol="ETH",
        explorer_api_type="etherscan_v2",
        explorer_api_url="https://api.etherscan.io/v2/api",
        explorer_chainid=42161,
        rpc_url="https://arb1.arbitrum.io/rpc",
        explorer_web="https://arbiscan.io",
    ),
    ChainDef(
        id="base",
        name="Base",
        kind="evm",
        chain_id=8453,
        native_symbol="ETH",
        explorer_api_type="etherscan_v2",
        explorer_api_url="https://api.etherscan.io/v2/api",
        explorer_chainid=8453,
        rpc_url="https://mainnet.base.org",
        explorer_web="https://basescan.org",
    ),
    ChainDef(
        id="okc",
        name="OKT Chain",
        kind="evm",
        chain_id=66,
        native_symbol="OKT",
        explorer_api_type="etherscan_v2",
        explorer_api_url="https://api.etherscan.io/v2/api",
        explorer_chainid=66,
        rpc_url="https://exchainrpc.okex.org",
        explorer_web="https://www.oklink.com/okc",
    ),
    ChainDef(
        id="xlayer",
        name="X Layer",
        kind="evm",
        chain_id=196,
        native_symbol="OKB",
        explorer_api_type="etherscan_v2",
        explorer_api_url="https://api.etherscan.io/v2/api",
        explorer_chainid=196,
        rpc_url="https://rpc.xlayer.tech",
        explorer_web="https://www.oklink.com/xlayer",
    ),
    ChainDef(
        id="memecore",
        name="MemeCore",
        kind="evm",
        chain_id=4352,
        native_symbol="M",
        explorer_api_type="etherscan_v2",
        explorer_api_url="https://api.etherscan.io/v2/api",
        explorer_chainid=4352,
        rpc_url="https://rpc.memecore.net",
        explorer_web="https://memecorescan.io",
    ),
    ChainDef(
        id="solana",
        name="Solana",
        kind="solana",
        chain_id=None,
        native_symbol="SOL",
        explorer_api_type="helius",
        explorer_api_url="https://api.helius.xyz",
        explorer_chainid=None,
        rpc_url="https://api.mainnet-beta.solana.com",
        explorer_web="https://solscan.io",
    ),
]

CHAIN_BY_ID = {c.id: c for c in CHAIN_DEFS}

CHAIN_ICONS = {
    "eth": "https://cdn.jsdelivr.net/gh/trustwallet/assets@master/blockchains/ethereum/info/logo.png",
    "bsc": "https://cdn.jsdelivr.net/gh/trustwallet/assets@master/blockchains/smartchain/info/logo.png",
    "arbitrum": "https://cdn.jsdelivr.net/gh/trustwallet/assets@master/blockchains/arbitrum/info/logo.png",
    "base": "https://cdn.jsdelivr.net/gh/trustwallet/assets@master/blockchains/base/info/logo.png",
    "okc": "https://cdn.jsdelivr.net/gh/trustwallet/assets@master/blockchains/okc/info/logo.png",
    "xlayer": "https://cdn.jsdelivr.net/gh/trustwallet/assets@master/blockchains/okx/info/logo.png",
    "memecore": "https://icons.llamao.fi/icons/chains/rsz_memecore.jpg",
    "solana": "https://cdn.jsdelivr.net/gh/trustwallet/assets@master/blockchains/solana/info/logo.png",
}

CEX_DEFS = [
    {
        "id": "binance",
        "name": "Binance",
        "needs_passphrase": False,
        "icon": "https://icons.llamao.fi/icons/exchanges/binance.jpg",
    },
    {
        "id": "okx",
        "name": "OKX",
        "needs_passphrase": True,
        "icon": "https://icons.llamao.fi/icons/exchanges/okx.jpg",
    },
    {
        "id": "gate",
        "name": "Gate.io",
        "needs_passphrase": False,
        "icon": "https://icons.llamao.fi/icons/exchanges/gate.jpg",
    },
    {
        "id": "bitget",
        "name": "Bitget",
        "needs_passphrase": True,
        "icon": "https://icons.llamao.fi/icons/exchanges/bitget.jpg",
    },
    {
        "id": "htx",
        "name": "HTX",
        "needs_passphrase": False,
        "icon": "https://cdn.jsdelivr.net/gh/spothq/cryptocurrency-icons@master/128/color/ht.png",
    },
]

WRAP_SYMBOLS = {
    "WETH": "ETH",
    "WBNB": "BNB",
    "WSOL": "SOL",
    "WOKB": "OKB",
    "WOKT": "OKT",
}

STABLES = {"USDT", "USDC", "USD", "BUSD", "FDUSD", "DAI", "TUSD", "USDE", "USDD"}

COINGECKO_IDS = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "BNB": "binancecoin",
    "SOL": "solana",
    "OKB": "okb",
    "OKT": "oec-token",
    "M": "memecore",
    "USDT": "tether",
    "USDC": "usd-coin",
    "DAI": "dai",
    "FDUSD": "first-digital-usd",
    "BUSD": "binance-usd",
    "XRP": "ripple",
    "DOGE": "dogecoin",
    "ADA": "cardano",
    "AVAX": "avalanche-2",
    "DOT": "polkadot",
    "LINK": "chainlink",
    "MATIC": "matic-network",
    "POL": "polygon-ecosystem-token",
    "ARB": "arbitrum",
    "OP": "optimism",
    "SUI": "sui",
    "APT": "aptos",
    "NEAR": "near",
    "ATOM": "cosmos",
    "LTC": "litecoin",
    "BCH": "bitcoin-cash",
    "UNI": "uniswap",
    "AAVE": "aave",
    "PEPE": "pepe",
    "SHIB": "shiba-inu",
    "TRX": "tron",
    "TON": "the-open-network",
    "HYPE": "hyperliquid",
    "WIF": "dogwifcoin",
    "BONK": "bonk",
    "JUP": "jupiter-exchange-solana",
}


def canonical_symbol(symbol: str | None) -> str:
    raw = (symbol or "").upper().strip()
    if not raw:
        return "UNKNOWN"
    if raw.endswith("USDT") and raw not in STABLES and len(raw) > 4 and raw != "USDT":
        pass
    return WRAP_SYMBOLS.get(raw, raw)
