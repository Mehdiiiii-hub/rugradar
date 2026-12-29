"""Collect the evidence: read the chain and the market, conclude nothing.

Six independent checks. When a source does not answer, the check is recorded
as "unanswered" and the scan goes on: a question without an answer must show
up in the verdict, never disappear.
"""

import base64
import time
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime

from rugradar import names, programs
from rugradar.models import (
    Evidence,
    Holder,
    Insider,
    Launch,
    LpStatus,
    Namesake,
    Pool,
    clean_label,
)
from rugradar.rpc import DexScreener, SolanaRPC, SourceError
from rugradar.solana import b58decode, b58encode, find_pda, has_private_key, is_address

CHECKS = {
    "control": "Token controls",
    "holders": "Holders",
    "market": "Market",
    "lp": "Liquidity ownership",
    "launch": "Launch block",
    "funding": "Launch wallets' money",
    "namesakes": "Same name elsewhere",
}

NOT_RUN = "not applicable: this check did not exist when the case was saved"

UNKNOWN_QUOTES = 3        # how many unusual quote tokens to look up
FIRST_TRANSACTIONS = 4    # how far to look for the first SOL a wallet received
TRACED_WALLETS = 12       # the largest launch buyers, three calls each
SIGNATURE_PAGE = 1000     # the most an RPC returns at once
BUSY_WINDOW = 86_400      # an address that fills a page in a day is not a person
NEW_HUB_AGE = 7 * 86_400  # busy, but younger than this when it paid: maybe not an exchange


class NotApplicable(Exception):
    """The check makes no sense for this token."""


def collect(mint: str, rpc: SolanaRPC, dex: DexScreener, now: int | None = None,
            progress: Callable[[str, str], None] = lambda check, status: None) -> Evidence:
    """Run every check. `progress` is told when each one starts and ends."""
    if not is_address(mint):
        raise ValueError(f"{mint!r} is not a Solana address")
    ev = Evidence(mint=mint, scanned_at=now or int(time.time()), rpc_host=rpc.host)

    # Without the mint account there is nothing to analyse: let errors through.
    progress("control", "running")
    _read_control(ev, rpc)
    ev.checks["control"] = "ok"
    progress("control", "ok")

    curve = _Once(lambda: _read_curve(mint, rpc))
    for name, check in {
        "holders": lambda: _read_holders(ev, rpc),
        "market": lambda: _read_market(ev, dex),
        "lp": lambda: _read_lp(ev, rpc, curve),
        "launch": lambda: _read_launch(ev, rpc, curve),
        "funding": lambda: _read_funding(ev, rpc),
        "namesakes": lambda: _read_namesakes(ev, dex),
    }.items():
        progress(name, "running")
        _run(ev, name, check)
        progress(name, ev.checks[name])
    return ev


class _Once:
    """Call a function at most once, two checks need the bonding curve."""

    def __init__(self, function: Callable):
        self._function, self._result, self._done = function, None, False

    def __call__(self):
        if not self._done:
            self._result, self._done = self._function(), True
        return self._result


def _run(ev: Evidence, name: str, check: Callable[[], None]) -> None:
    try:
        check()
        ev.checks[name] = "ok"
    except NotApplicable as exc:
        ev.checks[name] = f"not applicable: {exc}"
    except SourceError as exc:
        ev.checks[name] = f"unanswered: {exc}"
    except (AttributeError, KeyError, TypeError, ValueError, IndexError, StopIteration) as exc:
        # A format we did not expect must not pass for a clean result.
        ev.checks[name] = f"unanswered: unexpected data ({type(exc).__name__})"


# --- 1. Token controls ------------------------------------------------------

def _read_control(ev: Evidence, rpc: SolanaRPC) -> None:
    account = rpc.account(ev.mint)
    if account is None:
        raise ValueError("no account exists at this address")
    data = account["data"]
    parsed = data.get("parsed") if isinstance(data, dict) else None
    if not parsed or parsed.get("type") != "mint":
        raise ValueError("this address is not a token (maybe a wallet or a pool address?)")
    info = parsed["info"]
    ev.program = data["program"]
    ev.decimals = info["decimals"]
    ev.supply = int(info["supply"])
    ev.mint_authority = info.get("mintAuthority")
    ev.freeze_authority = info.get("freezeAuthority")
    ev.extensions = info.get("extensions", [])
    for ext in ev.extensions:
        if ext["extension"] == "tokenMetadata":
            _read_label(ev, ext["state"].get("name"), ext["state"].get("symbol"))


def _read_label(ev: Evidence, name: str | None, symbol: str | None) -> None:
    """Keep a clean copy of the name, and remember what the raw one was hiding."""
    if ev.name or ev.symbol:
        return
    ev.name, ev.symbol = clean_label(name), clean_label(symbol, 12)
    ev.name_tricks = list(dict.fromkeys(names.tricks(name) + names.tricks(symbol)))


# --- 2. Holders -------------------------------------------------------------

def _read_holders(ev: Evidence, rpc: SolanaRPC) -> None:
    ev.holders = holders_of(ev.mint, rpc)


def holders_of(mint: str, rpc: SolanaRPC) -> list[Holder]:
    """The top holders of a mint, one entry per owner.

    The RPC returns the 20 largest token *accounts*. One person can own
    several, so accounts are merged by owner before anything is measured.
    """
    largest = [a for a in rpc.largest_accounts(mint) if int(a["amount"]) > 0]
    details = rpc.accounts([a["address"] for a in largest])

    amounts: dict[str, int] = defaultdict(int)
    frozen: set[str] = set()
    for account, detail in zip(largest, details, strict=True):
        if detail is None:
            continue  # closed between the two calls
        info = detail["data"]["parsed"]["info"]
        amounts[info["owner"]] += int(account["amount"])
        if info.get("state") == "frozen":
            frozen.add(info["owner"])

    owners = list(amounts)
    holders = []
    for owner, account in zip(owners, rpc.accounts(owners, "base64"), strict=True):
        kind, label = classify(owner, account["owner"] if account else None)
        holders.append(Holder(owner, amounts[owner], kind, label, owner in frozen))
    return sorted(holders, key=lambda h: h.amount, reverse=True)


def classify(owner: str, owner_program: str | None) -> tuple[str, str]:
    """Is this owner a person, an exchange, a pool, a lock, a burn address or something else?"""
    if owner in programs.BURN_ADDRESSES:
        return "burned", programs.BURN_ADDRESSES[owner]
    if owner in programs.EXCHANGES:
        return "exchange", programs.EXCHANGES[owner]
    if owner in programs.LOCKERS or owner_program in programs.LOCKERS:
        return "locked", programs.LOCKERS.get(owner) or programs.LOCKERS[owner_program]
    if owner in programs.POOL_AUTHORITIES:
        return "pool", programs.POOL_AUTHORITIES[owner]
    if owner_program in programs.POOL_PROGRAMS:
        return "pool", programs.POOL_PROGRAMS[owner_program]
    if has_private_key(owner):
        return "wallet", ""
    return "program", "unidentified program or multisig"


# --- 3. Market --------------------------------------------------------------

def _read_market(ev: Evidence, dex: DexScreener) -> None:
    for pair in dex.pairs(ev.mint):
        if pair["baseToken"]["address"] != ev.mint:
            continue
        _read_label(ev, pair["baseToken"].get("name"), pair["baseToken"].get("symbol"))
        created = pair.get("pairCreatedAt")
        day = (pair.get("txns") or {}).get("h24") or {}
        liquidity = pair.get("liquidity") or {}
        ev.pools.append(Pool(
            address=pair["pairAddress"],
            dex=clean_label(pair.get("dexId")),
            quote=(pair.get("quoteToken") or {}).get("address") or "",
            liquidity_usd=liquidity.get("usd"),
            base_tokens=liquidity.get("base"),
            market_cap_usd=pair.get("marketCap"),
            created_at=created // 1000 if created else None,  # sent in milliseconds
            buys_24h=day.get("buys", 0),
            sells_24h=day.get("sells", 0),
        ))
    ev.pools.sort(key=lambda p: p.liquidity_usd or 0, reverse=True)

    # pump.fun also pairs tokens with other tokens, tokenised shares for example.
    unknown = list(dict.fromkeys(p.quote for p in ev.pools
                                 if p.quote and p.quote not in programs.TRUSTED_QUOTES))
    for quote in unknown[:UNKNOWN_QUOTES]:
        depth = max((float((pair.get("liquidity") or {}).get("usd") or 0) for pair in dex.pairs(quote)
                     if pair["baseToken"]["address"] == quote
                     and (pair.get("quoteToken") or {}).get("address") in programs.TRUSTED_QUOTES),
                    default=0.0)
        for pool in ev.pools:
            if pool.quote == quote:
                pool.quote_depth_usd = depth


# --- 4. Liquidity ownership -------------------------------------------------

# Where each pool program stores its LP mint and its LP total, in bytes.
# "total" ignores burns, so total - current supply = burned LP tokens.
_LP_LAYOUTS = {
    programs.PUMPSWAP: (107, 203),
    programs.RAYDIUM_CPMM: (136, 333),
    programs.RAYDIUM_V4: (464, 720),
}


def _read_lp(ev: Evidence, rpc: SolanaRPC, curve: Callable) -> None:
    state = curve()
    if state and not state["complete"]:
        ev.curve = state["reserves"]
        raise NotApplicable("still on the pump.fun curve, no one holds LP tokens")
    if ev.checks.get("market") != "ok":
        raise SourceError("the pool is unknown because the market check failed")
    pool = ev.main_pool
    if pool is None:
        raise NotApplicable("no pool")

    account = rpc.account(pool.address, "base64")
    if account is None:
        raise SourceError("the main pool account was not found")
    program = account["owner"]
    pool_type = programs.POOL_PROGRAMS.get(program, "unknown pool type")
    if program not in _LP_LAYOUTS:
        raise SourceError(f"{pool_type}: liquidity is not held as LP tokens, "
                          "RugRadar cannot tell who can withdraw it")

    raw = _raw(account)
    mint_at, total_at = _LP_LAYOUTS[program]
    lp_mint = b58encode(raw[mint_at:mint_at + 32])
    total = _u64(raw, total_at)
    remaining = rpc.supply(lp_mint)
    lp = LpStatus(pool.address, pool_type, lp_mint, total, burned=max(0, total - remaining))
    if remaining:
        lp.holders = holders_of(lp_mint, rpc)
    ev.lp = lp


# --- 5. Launch block --------------------------------------------------------

def _read_curve(mint: str, rpc: SolanaRPC) -> dict | None:
    """Read the pump.fun bonding curve of this mint, None if there is none."""
    address, _ = find_pda([b"bonding-curve", b58decode(mint)], programs.PUMP)
    account = rpc.account(address, "base64")
    if account is None or account["owner"] != programs.PUMP:
        return None
    raw = _raw(account)
    recorded = len(raw) >= 206  # older curves do not store their creation slot
    return {
        "address": address,
        "complete": bool(raw[48]),
        "slot": _u64(raw, 166) if recorded else 0,
        "creator": b58encode(raw[174:206]) if recorded else b58encode(raw[49:81]),
        # The curve prices the token as if it held these virtual reserves. Only the
        # real quote reserve can actually be paid out.
        "reserves": {"virtual_tokens": _u64(raw, 8), "virtual_quote": _u64(raw, 16),
                     "real_quote": _u64(raw, 32)},
    }


def _read_launch(ev: Evidence, rpc: SolanaRPC, curve: Callable) -> None:
    state = curve()
    if state is None:
        raise NotApplicable("not launched on pump.fun")
    if not state["slot"]:
        since = datetime(2026, 11, 27, tzinfo=UTC)
        raise NotApplicable(f"created before pump.fun recorded launch slots ({since:%d %b %Y})")

    launch = Launch(slot=state["slot"], creator=state["creator"])
    block = rpc.block(state["slot"])
    launch.time = block.get("blockTime")
    net = net_changes(block, ev.mint)
    net.pop(state["address"], None)
    launch.creator_bought = max(0, net.pop(launch.creator, 0))
    launch.buyers = _outsiders({owner: amount for owner, amount
                                in sorted(net.items(), key=lambda item: -item[1]) if amount > 0}, rpc)
    launch.creator_holds = rpc.balance_of(launch.creator, ev.mint)
    ev.launch = launch


def _outsiders(gained: dict[str, int], rpc: SolanaRPC) -> dict[str, int]:
    """Leave out pools, locks and burns: they received tokens, they did not buy them.

    A creator who buys the whole curve at once opens the next pool in the same block,
    and that pool then looks like the largest buyer of the launch.
    """
    accounts = rpc.accounts(list(gained), "base64")
    return {owner: amount for (owner, amount), account in zip(gained.items(), accounts, strict=True)
            if classify(owner, account["owner"] if account else None)[0]
            not in ("pool", "locked", "burned")}


def net_changes(block: dict, mint: str) -> dict[str, int]:
    """How much of this token each owner gained or lost during one block."""
    net: dict[str, int] = defaultdict(int)
    for tx in block["transactions"]:
        meta = tx["meta"]
        if meta["err"] is not None:
            continue
        for sign, key in ((-1, "preTokenBalances"), (1, "postTokenBalances")):
            for balance in meta.get(key) or []:
                if balance["mint"] == mint and balance.get("owner"):
                    net[balance["owner"]] += sign * int(balance["uiTokenAmount"]["amount"])
    return dict(net)


# --- 6. Launch wallets' money ----------------------------------------------

def _read_funding(ev: Evidence, rpc: SolanaRPC) -> None:
    """Follow the money one step back from each wallet that bought at launch."""
    if ev.launch is None:
        raise NotApplicable("no launch block to trace")
    if not ev.launch.buyers:
        raise NotApplicable("nobody else bought in the launch block")
    buyers = list(ev.launch.buyers.items())[:TRACED_WALLETS]
    insiders = [trace(wallet, bought, ev.mint, rpc) for wallet, bought in buyers]

    kinds: dict[str, tuple[str, int | None]] = {}
    # The oldest payment first: it shows the funder at its youngest.
    for insider in sorted((i for i in insiders if i.funder), key=lambda i: i.funded_at or 0):
        if insider.funder not in kinds:
            kinds[insider.funder] = funder_kind(insider.funder, ev.launch.creator, rpc,
                                                insider.payment, insider.funded_at)
        insider.funder_kind, insider.funder_age = kinds[insider.funder]
    ev.launch.insiders = insiders


def trace(wallet: str, bought: int, mint: str, rpc: SolanaRPC) -> Insider:
    """What a launch wallet still holds, and who sent it its very first SOL."""
    insider = Insider(wallet, bought, holds=rpc.balance_of(wallet, mint))
    history = rpc.signatures(wallet, SIGNATURE_PAGE)
    if len(history) >= SIGNATURE_PAGE:
        insider.established = True
        return insider
    # The very first one is not always a payment: anybody can send a token to a new wallet.
    earliest = [s["signature"] for s in reversed(history) if s["err"] is None]
    for signature in earliest[:FIRST_TRANSACTIONS]:
        tx = rpc.transaction(signature)
        if tx and (sender := sender_of(tx, wallet)):
            insider.funder, insider.funded_at = sender, tx.get("blockTime")
            insider.payment = signature
            break
    return insider


def sender_of(tx: dict, receiver: str) -> str:
    """Who paid SOL to `receiver` in this transaction, empty if nobody did."""
    keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
    signers = {k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"] if k["signer"]}
    changes = {key: after - before for key, before, after in
               zip(keys, tx["meta"]["preBalances"], tx["meta"]["postBalances"], strict=True)}
    if changes.get(receiver, 0) <= 0:
        return ""
    payers = [key for key in signers if key != receiver and changes[key] < 0]
    return min(payers, key=changes.get, default="")


def funder_kind(funder: str, creator: str, rpc: SolanaRPC, payment: str = "",
                paid_at: int | None = None) -> tuple[str, int | None]:
    """The creator, a person, or a service that pays thousands of strangers.

    Withdrawals from an exchange give many unrelated wallets the same funder.
    Rather than trusting a list of exchanges, look at how busy the address is.

    Being busy is cheap to fake, so the question is asked twice: is it busy today, and
    was it already busy when it paid this wallet? An address that answers yes then no is
    a "new hub", returned with its age at that moment. It can be an exchange that opened
    a fresh address, or one person running thousands of wallets: the chain cannot tell.
    """
    if funder == creator:
        return "creator", None
    if funder in programs.EXCHANGES:
        return "service", None
    times = [s["blockTime"] for s in rpc.signatures(funder, SIGNATURE_PAGE) if s.get("blockTime")]
    if len(times) < SIGNATURE_PAGE or times[0] - times[-1] >= BUSY_WINDOW:
        return "wallet", None
    if not payment or not paid_at:
        return "service", None
    earlier = rpc.signatures(funder, SIGNATURE_PAGE, before=payment)
    if len(earlier) >= SIGNATURE_PAGE:
        return "service", None
    age = max(0, paid_at - min((s["blockTime"] for s in earlier if s.get("blockTime")),
                               default=paid_at))
    return ("new hub", age) if age < NEW_HUB_AGE else ("service", None)


# --- 7. Same name elsewhere --------------------------------------------------

def _read_namesakes(ev: Evidence, dex: DexScreener) -> None:
    """Other Solana tokens that read the same, whatever their symbol."""
    wanted = names.skeleton(ev.name)
    if not wanted:
        raise NotApplicable("the token has no readable name")
    found: dict[str, Namesake] = {}
    for pair in dex.search(ev.name):
        token = pair["baseToken"]
        if (pair.get("chainId") != "solana" or token["address"] == ev.mint
                or names.skeleton(clean_label(token.get("name"))) != wanted):
            continue
        other = found.setdefault(token["address"], Namesake(token["address"]))
        if created := pair.get("pairCreatedAt"):
            other.created_at = min(other.created_at or created // 1000, created // 1000)
        other.liquidity_usd = max(other.liquidity_usd,
                                  float((pair.get("liquidity") or {}).get("usd") or 0))
    ev.namesakes = sorted(found.values(), key=lambda n: -n.liquidity_usd)


# --- Helpers ----------------------------------------------------------------

def _raw(account: dict) -> bytes:
    return base64.b64decode(account["data"][0])


def _u64(raw: bytes, offset: int) -> int:
    if len(raw) < offset + 8:
        raise ValueError("account shorter than expected")
    return int.from_bytes(raw[offset:offset + 8], "little")
