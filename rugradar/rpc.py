"""Read-only clients for Solana JSON-RPC and DexScreener.

RugRadar only ever reads public data. It never asks for a wallet, a private
key or a signature.
"""

import itertools
import time
from urllib.parse import urlparse

import requests

PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
DEXSCREENER = "https://api.dexscreener.com/token-pairs/v1/solana/"
DEXSCREENER_SEARCH = "https://api.dexscreener.com/latest/dex/search"

_RETRIES = 4
_MIN_INTERVAL = 0.12  # seconds between calls: stays under a free 10 req/s plan


class SourceError(RuntimeError):
    """A data source could not answer."""


class SolanaRPC:
    def __init__(self, url: str = PUBLIC_RPC):
        parsed = urlparse(url)
        local = parsed.hostname in ("localhost", "127.0.0.1")
        if parsed.scheme != "https" and not local:
            raise SourceError("The RPC URL must start with https://")
        self._url = url
        self.host = parsed.hostname or ""  # the only part ever shown: the URL holds the API key
        self._ids = itertools.count(1)
        self._last_call = 0.0

    def call(self, method: str, params: list, timeout: int = 30):
        if method == "getTokenLargestAccounts" and self.host == urlparse(PUBLIC_RPC).hostname:
            raise SourceError("the public Solana RPC does not serve the holder list, "
                              "set SOLANA_RPC_URL to a free provider key")
        body = {"jsonrpc": "2.0", "id": next(self._ids), "method": method, "params": params}
        for attempt in range(_RETRIES):
            time.sleep(max(0.0, self._last_call + _MIN_INTERVAL - time.monotonic()))
            self._last_call = time.monotonic()
            try:
                response = requests.post(self._url, json=body, timeout=timeout)
            except requests.RequestException as exc:
                # "from None": the original exception text contains the full URL.
                raise SourceError(f"{self.host} is unreachable ({type(exc).__name__})") from None
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            break
        else:
            raise SourceError(f"{self.host} keeps refusing {method} (HTTP {response.status_code})")
        if response.status_code in (401, 403):
            raise SourceError(f"{self.host} refused the API key (HTTP {response.status_code}). "
                              "Check SOLANA_RPC_URL in the .env file")
        try:
            data = response.json()
        except ValueError:
            raise SourceError(f"{self.host} answered HTTP {response.status_code} to {method}") from None
        if "error" in data:
            raise SourceError(f"{method}: {data['error'].get('message', 'RPC error')}")
        if "result" not in data:
            raise SourceError(f"{self.host} answered HTTP {response.status_code} to {method}")
        return data["result"]

    def account(self, address: str, encoding: str = "jsonParsed") -> dict | None:
        return self.call("getAccountInfo", [address, {"encoding": encoding}])["value"]

    def accounts(self, addresses: list[str], encoding: str = "jsonParsed") -> list[dict | None]:
        found = []
        for start in range(0, len(addresses), 100):  # the most one call accepts
            page = addresses[start:start + 100]
            found += self.call("getMultipleAccounts", [page, {"encoding": encoding}])["value"]
        return found

    def largest_accounts(self, mint: str) -> list[dict]:
        return self.call("getTokenLargestAccounts", [mint])["value"]

    def supply(self, mint: str) -> int:
        return int(self.call("getTokenSupply", [mint])["value"]["amount"])

    def balance_of(self, owner: str, mint: str) -> int:
        result = self.call("getTokenAccountsByOwner",
                           [owner, {"mint": mint}, {"encoding": "jsonParsed"}])
        return sum(int(a["account"]["data"]["parsed"]["info"]["tokenAmount"]["amount"])
                   for a in result["value"])

    def signatures(self, address: str, limit: int = 1000, before: str = "") -> list[dict]:
        """Transactions of an address, newest first, or those older than one of them."""
        config = {"limit": limit} | ({"before": before} if before else {})
        return self.call("getSignaturesForAddress", [address, config])

    def transaction(self, signature: str) -> dict | None:
        return self.call("getTransaction", [signature, {
            "encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])

    def block(self, slot: int) -> dict:
        """One block, with only what is needed: accounts and token balances."""
        return self.call("getBlock", [slot, {
            "encoding": "jsonParsed", "transactionDetails": "accounts",
            "maxSupportedTransactionVersion": 1, "rewards": False,
        }], timeout=90)


class DexScreener:
    def pairs(self, mint: str) -> list[dict]:
        return self._get(DEXSCREENER + mint) or []

    def search(self, name: str) -> list[dict]:
        """Pairs whose token matches this text, 30 at most, on every chain."""
        return (self._get(DEXSCREENER_SEARCH, q=name) or {}).get("pairs") or []

    @staticmethod
    def _get(url: str, **params):
        try:
            response = requests.get(url, params=params, timeout=20)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            raise SourceError(f"DexScreener did not answer ({type(exc).__name__})") from None
