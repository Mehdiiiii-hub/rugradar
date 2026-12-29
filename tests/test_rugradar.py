"""End-to-end and unit tests, all offline (see tests/fakechain.py)."""

import json
import traceback

import pytest
import requests

from rugradar import ai, case, names, programs
from rugradar.__main__ import main, rpc_from_env
from rugradar.changes import compare
from rugradar.collect import CHECKS, classify, collect, funder_kind, net_changes, sender_of
from rugradar.correlation import correlate_by_wallet
from rugradar.impact import scenarios
from rugradar.models import Evidence, Holder, Insider, Launch, LpStatus, Pool, clean_label
from rugradar.report import render_report
from rugradar.rpc import PUBLIC_RPC, SolanaRPC, SourceError
from rugradar.rules import analyze, duration, verdict
from rugradar.solana import is_address
from rugradar.traps import BY_HAND, TRAPS
from tests.fakechain import (
    NOW,
    SAMPLES,
    SCENARIOS,
    SUPPLY,
    FakeDex,
    FakeRPC,
    build,
    instant_dump,
    pair,
    pct,
    wallet,
)


def judge(ev):
    findings = analyze(ev)
    return verdict(ev, findings), {f.trap_id: f for f in findings}


def bare(**fields) -> Evidence:
    """A token with nothing wrong, where every check answered."""
    checks = dict.fromkeys(CHECKS, "ok")
    pools = [Pool("p", "dex", programs.SOL, 500_000.0, NOW - 90 * 86400, 900, 800)]
    return Evidence(**{"mint": wallet("bare"), "scanned_at": NOW, "supply": SUPPLY,
                       "checks": checks, "pools": pools} | fields)


# --- The scenarios, from raw RPC answers to verdict ---------------------

@pytest.mark.parametrize("name, level, traps", [
    ("honeypot", "CRITICAL", {"TKN-02", "TKN-03", "TKN-05", "HLD-01", "HLD-02",
                              "LIQ-01", "LIQ-03", "LIQ-05"}),
    ("liquidity_trap", "CRITICAL", {"LIQ-01"}),
    ("liquidity_trap_later", "HIGH", {"HLD-01", "HLD-02", "LIQ-02"}),
    ("bundled_launch", "CRITICAL", {"LCH-01", "LCH-03", "HLD-02", "LIQ-05"}),
    ("copycat", "CRITICAL", {"NAM-01", "NAM-02", "LCH-01", "LCH-03", "LCH-04", "LCH-05",
                             "LIQ-05", "LIQ-06"}),
    ("no_trap", "NO TRAP FOUND", set()),
])
def test_scenarios(name, level, traps):
    result, found = judge(build(name))
    assert result.level == level
    assert set(found) == traps


@pytest.mark.parametrize("name", SCENARIOS)
def test_sample_files_are_up_to_date_and_intact(name):
    ev, intact = case.load(SAMPLES / f"{name}.json")
    assert intact and ev.synthetic
    assert ev == build(name)


# --- Missing data must never look like good news -----------------------------

def test_a_bare_token_has_no_finding():
    result, found = judge(bare())
    assert result.level == "NO TRAP FOUND" and not found


@pytest.mark.parametrize("check", [c for c in CHECKS if c != "control"])
def test_unanswered_check_blocks_a_reassuring_verdict(check):
    ev = bare()
    ev.checks[check] = "unanswered: timeout"
    result = judge(ev)[0]
    assert result.level == "INCONCLUSIVE" and CHECKS[check].lower() in result.reason


def test_holder_list_refused_by_the_rpc():
    mint, rpc, dex = SCENARIOS["no_trap"]()
    rpc.down.add("getTokenLargestAccounts")
    ev = collect(mint, rpc, dex, now=NOW)
    assert "holders" in ev.unanswered
    assert judge(ev)[0].level == "INCONCLUSIVE"


def test_missing_data_does_not_hide_a_critical_finding():
    mint, rpc, dex = SCENARIOS["honeypot"]()
    rpc.down.add("getTokenLargestAccounts")
    assert judge(collect(mint, rpc, dex, now=NOW))[0].level == "CRITICAL"


def test_unknown_pool_type_is_not_guessed():
    mint, rpc, dex = SCENARIOS["no_trap"]()
    rpc.account_data[dex.pairs(mint)[0]["pairAddress"]]["owner"] = \
        "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo"
    ev = collect(mint, rpc, dex, now=NOW)
    assert "Meteora DLMM" in ev.unanswered["lp"]


def test_unexpected_format_is_reported():
    mint, rpc, dex = SCENARIOS["no_trap"]()
    dex._pairs = [{"surprise": True}]
    assert "unexpected data" in collect(mint, rpc, dex, now=NOW).unanswered["market"]


def test_public_rpc_explains_what_to_do():
    with pytest.raises(SourceError, match="SOLANA_RPC_URL"):
        SolanaRPC(PUBLIC_RPC).largest_accounts(wallet("x"))


# --- Token controls ----------------------------------------------------------

DEV = wallet("dev")


@pytest.mark.parametrize("extension, state, trap, severity", [
    ("permanentDelegate", {"delegate": DEV}, "TKN-03", "Critical"),
    ("defaultAccountState", {"accountState": "frozen"}, "TKN-04", "Critical"),
    ("transferHook", {"authority": None, "programId": DEV}, "TKN-06", "High"),
    ("transferHook", {"authority": DEV, "programId": None}, "TKN-06", "Medium"),
    ("pausableConfig", {"authority": DEV, "paused": False}, "TKN-07", "High"),
    ("pausableConfig", {"authority": None, "paused": True}, "TKN-07", "Critical"),
    ("nonTransferable", None, "TKN-08", "Critical"),
    ("unparseableExtension", None, "TKN-09", "Medium"),
    ("somethingNewIn2028", {"x": 1}, "TKN-09", "Medium"),
])
def test_dangerous_extensions(extension, state, trap, severity):
    _, found = judge(bare(extensions=[{"extension": extension, "state": state}]))
    assert found[trap].severity == severity


@pytest.mark.parametrize("extension, state", [
    ("permanentDelegate", {"delegate": None}),
    ("defaultAccountState", {"accountState": "initialized"}),
    ("transferHook", {"authority": None, "programId": None}),
    ("pausableConfig", {"authority": None, "paused": False}),
    ("metadataPointer", {"authority": DEV}),
])
def test_disabled_extensions_are_quiet(extension, state):
    assert not judge(bare(extensions=[{"extension": extension, "state": state}]))[1]


@pytest.mark.parametrize("old, new, authority, severity", [
    (0, 0, None, None), (0, 0, DEV, "Medium"), (300, 300, None, "Medium"), (0, 5000, DEV, "High"),
])
def test_transfer_fee(old, new, authority, severity):
    state = {"transferFeeConfigAuthority": authority,
             "olderTransferFee": {"transferFeeBasisPoints": old},
             "newerTransferFee": {"transferFeeBasisPoints": new}}
    _, found = judge(bare(extensions=[{"extension": "transferFeeConfig", "state": state}]))
    assert (found["TKN-05"].severity if found else None) == severity


def test_same_power_different_context():
    """Freeze and mint keys: a trap on an unknown token, policy on USDC."""
    unknown = judge(bare(mint_authority=DEV, freeze_authority=DEV))
    usdc = judge(bare(mint=programs.USDC, mint_authority=DEV, freeze_authority=DEV))
    assert unknown[0].level == "CRITICAL"
    assert usdc[0].level == "NO TRAP FOUND"
    assert "Circle" in usdc[1]["TKN-01"].evidence


# --- Holders, liquidity, launch ----------------------------------------------

def test_accounts_of_one_person_are_merged():
    ev = build("honeypot")
    assert ev.share(ev.holders[1].amount) == pytest.approx(0.24)  # 17.5% + 6.5%


def test_pools_locks_and_burns_are_not_insiders():
    kinds = ("pool", "locked", "burned")
    holders = [Holder(wallet(k), pct(30), k) for k in kinds]
    assert not judge(bare(holders=holders))[1]


def test_identified_exchange_is_not_a_whale():
    """Real case: 10.9% of BONK sits in a Robinhood wallet."""
    (robinhood, label), *_ = programs.EXCHANGES.items()
    kind, found_label = classify(robinhood, programs.SYSTEM_PROGRAM)
    assert (kind, found_label) == ("exchange", label)
    ev = bare(holders=[Holder(robinhood, pct(10.9), kind, label)])
    assert not judge(ev)[1] and not correlate_by_wallet(ev)


def test_known_addresses_are_valid():
    known = (programs.EXCHANGES, programs.LOCKERS, programs.POOL_PROGRAMS,
             programs.POOL_AUTHORITIES, programs.BURN_ADDRESSES, programs.TRUSTED_QUOTES)
    assert all(is_address(address) for group in known for address in group)


def test_unidentified_program_is_flagged_for_review():
    _, found = judge(bare(holders=[Holder(DEV, pct(30), "program")]))
    assert found["HLD-03"].confidence == "Needs verification"


def test_fake_dollars_do_not_count_as_liquidity():
    """A pool against a worthless token can display any amount."""
    fake = Pool("p", "dex", wallet("worthless"), 9_000_000.0, NOW - 90 * 86400, 10, 10)
    _, found = judge(bare(pools=[fake]))
    assert found["LIQ-02"].severity == "High"


def test_main_pool_prefers_real_money():
    real = Pool("real", "dex", programs.SOL, 50_000.0)
    fake = Pool("fake", "dex", wallet("worthless"), 9_000_000.0)
    assert bare(pools=[fake, real]).main_pool is real


def test_failed_and_foreign_transactions_are_ignored():
    mint, rpc, _ = SCENARIOS["bundled_launch"]()
    (block,) = rpc.blocks.values()
    net = net_changes(block, mint)
    assert wallet("stranger") not in net
    assert net[wallet("bundle dev")] == pct(3.1)


def test_older_curves_are_not_applicable():
    mint, rpc, dex = SCENARIOS["bundled_launch"]()
    rpc.add_curve(mint, wallet("bundle dev"), 0, complete=False, size=150)
    ev = collect(mint, rpc, dex, now=NOW)
    assert ev.launch is None and ev.checks["launch"].startswith("not applicable")


def test_correlation_finds_the_single_point_of_control():
    top = correlate_by_wallet(build("honeypot"))[0]
    assert top.address == wallet("honeypot dev") and len(top.powers) == 5
    assert not correlate_by_wallet(build("no_trap"))


# --- Names -------------------------------------------------------------------

@pytest.mark.parametrize("name", ["BONK", "bonk ", "$BONK", "B0NK", "B\u041eNK", "BO\u200bNK", "B\u00d3NK"])
def test_copies_of_a_known_name_are_recognised(name):
    assert names.copied_token(wallet("copy"), name, "")[0] == "BONK"


@pytest.mark.parametrize("symbol, name", [("BONKERS", "Bonkers"), ("PLNT", "Paper Lantern"), ("", "")])
def test_close_names_are_not_accused(symbol, name):
    assert names.copied_token(wallet("copy"), symbol, name) is None


def test_the_real_token_does_not_copy_itself():
    for mint, labels in programs.KNOWN_TOKENS.items():
        assert is_address(mint) and names.copied_token(mint, labels[0], "") is None


@pytest.mark.parametrize("text, count", [
    ("B\u041eNK", 1),                        # one Cyrillic letter among Latin ones
    ("BO\u200bNK", 1), ("\u202eKNOB", 1),     # invisible, then reversed
    ("\u041c\u0435\u043c", 0),               # a real Russian word
    ("caf\u00e9", 0), ("\U0001f468\u200d\U0001f4bb", 0), (None, 0),
])
def test_deceptive_characters(text, count):
    assert len(names.tricks(text)) == count


# --- Launch wallets and their money ------------------------------------------

def launch_of(*insiders: Insider, **fields) -> Evidence:
    return bare(launch=Launch(1, DEV, insiders=list(insiders), **fields))


BANK = wallet("bank")


def insider(i, bought=2.0, holds=None, funder=BANK, kind="wallet") -> Insider:
    return Insider(wallet(f"insider {i}"), pct(bought), pct(bought if holds is None else holds),
                   funder, kind)


def test_who_paid_for_the_launch_wallets():
    insiders = build("bundled_launch").launch.insiders
    assert [i.funder_kind for i in insiders] == ["wallet"] * 7 + ["service", "unknown"]
    assert {i.funder for i in insiders[:7]} == {wallet("bundle bank")}
    assert insiders[8].established and not insiders[8].funder


@pytest.mark.parametrize("group, severity", [
    ([insider(0), insider(1)], None),                                     # two can be friends
    ([insider(i, bought=1) for i in range(3)], "Medium"),
    ([insider(i) for i in range(3)], "High"),
    ([insider(i, bought=8) for i in range(3)], "Critical"),
    ([insider(i, bought=8, kind="service") for i in range(3)], None),     # the same exchange
    ([insider(i, bought=8, funder="", kind="unknown") for i in range(3)], None),
    ([insider(0, bought=6, funder=DEV, kind="creator")], "High"),         # one is enough here
])
def test_shared_funder(group, severity):
    found = judge(launch_of(*group))[1].get("LCH-03")
    assert (found.severity if found else None) == severity


def test_launch_wallets_that_sold():
    assert "LCH-04" in judge(launch_of(insider(0, 6, holds=1)))[1]
    assert "LCH-04" not in judge(launch_of(insider(0, 6, holds=5)))[1]
    assert "LCH-04" not in judge(launch_of(insider(0, 6, holds=20)))[1]  # bought more since
    # A wallet that bought more must not hide another one that sold everything.
    assert "LCH-04" in judge(launch_of(insider(0, 6, holds=0), insider(1, 6, holds=20)))[1]
    assert "LCH-05" in judge(launch_of(creator_bought=pct(4), creator_holds=0))[1]
    assert "LCH-05" not in judge(launch_of(creator_bought=pct(4), creator_holds=None))[1]


# --- What the first real token taught -----------------------------------------

def test_a_pool_is_not_a_launch_buyer():
    ev = collect(*instant_dump(), now=NOW)
    pool, sniper = ev.main_pool.address, wallet("instant sniper")
    assert pool not in ev.launch.buyers and [i.wallet for i in ev.launch.insiders] == [sniper]
    result, found = judge(ev)
    assert found["LCH-01"].severity == "Medium" and "1 wallet other than" in found["LCH-01"].evidence
    assert all(pool not in s.who for s in scenarios(ev))
    assert result.level == "CRITICAL" and "79.3%" in found["LCH-05"].evidence


def namesake(label, name="Quick Soup", hours=19.0, usd=None, chain="solana"):
    found = pair(wallet(label), f"pool {label}", "pumpfun", name, "SI", usd, hours, 1, 1)
    return found | {"chainId": chain}


def scan_among(*found):
    mint, rpc, dex = instant_dump()
    ev = collect(mint, rpc, FakeDex(dex.pairs(mint), found=found), now=NOW)
    return ev, judge(ev)[1].get("NAM-03")


def test_a_name_that_many_tokens_took_at_once():
    """18 Solana tokens were named Souper Inu in 22 minutes, for 30 pairs on three chains."""
    ev, found = scan_among(namesake("first", usd=32_142), namesake("first", hours=18.9, usd=284),
                           namesake("second", "QUICK  SOUP", hours=18.5), namesake("later", hours=2),
                           namesake("other chain", chain="bsc", usd=9e6), namesake("x", "Quick Soup 2"))
    assert ev.namesakes[0].mint == wallet("first") and len(ev.namesakes) == 3
    assert ev.namesakes[0].liquidity_usd == 32_142
    assert ev.namesakes[0].created_at == NOW - 19 * 3600
    assert "at least 3 other Solana tokens" in found.evidence and "2 older, 1 with more" in found.evidence
    assert ev.name not in found.evidence  # the model reads this line, and the creator wrote the name


def test_the_copied_original_is_not_blamed():
    assert scan_among(namesake("copy", hours=2, usd=100))[1] is None
    assert scan_among()[1] is None


def test_scan_survives_a_failed_name_search():
    mint, rpc, dex = instant_dump()
    dex.search = lambda name: (_ for _ in ()).throw(SourceError("DexScreener did not answer"))
    ev = collect(mint, rpc, dex, now=NOW)
    assert "namesakes" in ev.unanswered and judge(ev)[0].level == "CRITICAL"


@pytest.mark.parametrize("depth, solid", [(2_197_773, True), (40_000, False), (None, False)])
def test_pool_quoted_in_another_token(depth, solid):
    """The second real token traded against a tokenised share, and its main pool was ignored."""
    mint, rpc, _ = instant_dump()
    pool, share, other = wallet("canonical"), wallet("tokenised share"), wallet("side pool")
    pairs = [pair(mint, pool, "pumpswap", "Soup", "SI", 9_419, 18, 100, 90, quote=share, cap=13_429),
             pair(mint, other, "meteora", "Soup", "SI", 757, 18, 9, 9, cap=40_384)]
    quoted = [pair(share, "x", "raydium", "Share", "SHR", depth, 5000, 1, 1, quote=programs.USDC),
              pair(share, "y", "pumpswap", "Share", "SHR", 9e9, 5000, 1, 1, quote=wallet("junk"))]
    ev = collect(mint, rpc, FakeDex(pairs, {share: quoted if depth else []}), now=NOW)
    assert ev.main_pool.address == (pool if solid else other)
    assert ev.liquidity_usd == (10_176 if solid else 757)
    assert ev.market_cap == (13_429 if solid else 40_384)
    earlier = collect(mint, rpc, FakeDex(pairs, {share: []}), now=NOW - 60)
    assert not [c for c in compare(earlier, ev) if "liquidity went" in c.text]


def test_a_gift_is_not_mistaken_for_the_first_payment():
    (sniper,) = collect(*instant_dump(), now=NOW).launch.insiders
    assert sniper.funder == wallet("instant bank")


def test_market_cap_ignores_the_dead_curve():
    ev = collect(*instant_dump(), now=NOW)
    assert ev.market_cap == 1_265 and bare().market_cap == 0


def test_case_that_counted_the_pool_as_a_buyer_is_read_correctly():
    ev = collect(*instant_dump(), now=NOW)
    pool, data = ev.main_pool.address, ev.to_dict()
    data["launch"]["buyers"][pool] = pct(12.2)
    data["launch"]["insiders"].append(data["launch"]["insiders"][0] | {"wallet": pool})
    old, intact = case.load(json.dumps({"sha256": case.fingerprint(data), "evidence": data}))
    assert intact and judge(old)[0] == judge(ev)[0]
    assert old.launch == ev.launch


@pytest.mark.parametrize("bought, severity", [(2, "Medium"), (6, "High"), (25, "Critical")])
def test_the_more_the_creator_dumped_the_worse(bought, severity):
    found = judge(launch_of(creator_bought=pct(bought), creator_holds=0))[1]
    assert found["LCH-05"].severity == severity


def test_long_lists_of_accounts_are_split():
    rpc, sizes = FakeRPC(), []
    rpc._getMultipleAccounts = lambda a, _: sizes.append(len(a)) or {"value": [None] * len(a)}
    assert len(rpc.accounts([DEV] * 230)) == 230 and sizes == [100, 100, 30]


def test_busy_address_is_a_service_not_a_person():
    rpc = FakeRPC()
    rpc.busy("exchange", seconds_apart=60)
    rpc.busy("old trader", seconds_apart=600)
    robinhood = next(iter(programs.EXCHANGES))
    kinds = [funder_kind(a, DEV, rpc)[0] for a in ("exchange", "old trader", "new", DEV, robinhood)]
    assert kinds == ["service", "wallet", "wallet", "creator", "service"]


@pytest.mark.parametrize("age, expected", [
    (78, ("new hub", 78)),               # seen on the first real launch
    (26 * 60, ("new hub", 26 * 60)),
    (3 * 3600, ("service", None)),       # already more than a full page of transactions
    (0, ("new hub", 0)),
])
def test_was_it_already_busy_when_it_paid(age, expected):
    """Anybody can make an address busy today. Its past cannot be rewritten."""
    rpc, sniper = FakeRPC(), wallet("sniper")
    rpc.fund(sniper, "hub")
    paid_at = rpc.history[sniper][1]["blockTime"]
    rpc.busy("hub", seconds_apart=2, since=paid_at - age)
    kind, found = funder_kind("hub", DEV, rpc, f"funding of {sniper}", paid_at)
    assert kind == expected[0] and (found is None or abs(found - age) <= 6)


def test_new_hub_is_reported_without_accusing():
    group = [insider(i, bought=8, kind="new hub") for i in range(3)]
    for one in group:
        one.funder_age = 26 * 60
    found = judge(launch_of(*group))[1]["LCH-03"]
    assert found.severity == "Medium" and found.confidence == "Needs verification"
    assert "only 26 minutes old" in found.evidence
    assert "LCH-03" not in judge(launch_of(*group[:2]))[1]


@pytest.mark.parametrize("seconds, text", [
    (78, "78 seconds"), (150, "2 minutes"), (7199, "119 minutes"), (7200, "2 hours"), (90_000, "25 hours"), (200_000, "2 days")])
def test_duration(seconds, text):
    assert duration(seconds) == text


def test_sender_is_the_signer_who_paid():
    keys = [{"pubkey": p, "signer": s} for p, s in
            (("payer", True), ("receiver", False), ("bystander", False))]

    def tx(before, after):
        return {"transaction": {"message": {"accountKeys": keys}},
                "meta": {"preBalances": before, "postBalances": after}}
    assert sender_of(tx([100, 0, 50], [40, 55, 45]), "receiver") == "payer"
    assert sender_of(tx([100, 0, 50], [95, 0, 50]), "receiver") == ""       # received nothing
    assert sender_of(tx([100, 0, 50], [95, 5, 0]), "payer") == ""


def test_scan_continues_when_the_money_cannot_be_traced():
    mint, rpc, dex = SCENARIOS["bundled_launch"]()
    rpc.down.add("getSignaturesForAddress")
    ev = collect(mint, rpc, dex, now=NOW)
    assert "funding" in ev.unanswered and not ev.launch.insiders
    assert "LCH-01" in judge(ev)[1]


def test_progress_is_reported_in_order():
    seen = []
    mint, rpc, dex = SCENARIOS["no_trap"]()
    ev = collect(mint, rpc, dex, now=NOW, progress=lambda *event: seen.append(event))
    assert seen == [event for check in CHECKS for event in ((check, "running"), (check, ev.checks[check]))]


# --- What is left if they leave ----------------------------------------------

def test_sale_arithmetic():
    """A pool of 100 tokens and 100 dollars. Selling 100 more halves the money: 100 x 100 = 200 x 50."""
    pool = Pool("p", "dex", programs.SOL, 200.0, base_tokens=100.0)
    ev = bare(supply=1000, pools=[pool], lp=LpStatus("p", "dex", total=1, burned=1),
              holders=[Holder(DEV, 100, "wallet")])
    (sale,) = scenarios(ev)
    assert (sale.key, sale.supply, sale.money_out, sale.usd_out) == ("top", 0.1, 0.5, 50.0)
    assert sale.price_drop == pytest.approx(0.75)


def test_liquidity_exit_is_worth_half_of_the_pool():
    worst = scenarios(build("liquidity_trap"))[0]
    assert worst.key == "liquidity" and worst.money_out == pytest.approx(0.92)
    assert worst.usd_out == pytest.approx(61_200 / 2 * 0.92)


def test_no_forecast_without_a_known_formula():
    """Orca and Meteora pools do not follow x * y = k: say nothing rather than guess."""
    assert not scenarios(bare(holders=[Holder(DEV, pct(50), "wallet")]))


def test_a_sale_cannot_take_more_than_the_curve_holds():
    ev = bare(curve={"virtual_tokens": pct(50), "virtual_quote": 40, "real_quote": 10},
              holders=[Holder(DEV, pct(50), "wallet")])
    assert scenarios(ev)[0].money_out == 1.0


# --- Two scans of the same token ---------------------------------------------

def test_withdrawn_liquidity_is_seen_in_the_second_scan():
    before, after = build("liquidity_trap"), build("liquidity_trap_later")
    changes = compare(before, after)
    assert changes == compare(after, before)  # the order of the files does not matter
    assert [c.direction for c in changes] == ["worse"] * 3
    assert "$61,200 to $4,900" in changes[0].text and "92%" in changes[1].text


def test_nothing_moved():
    assert not compare(build("honeypot"), build("honeypot"))
    with pytest.raises(ValueError, match="two different tokens"):
        compare(build("honeypot"), build("no_trap"))


def test_controls_that_change_hands():
    old = bare(mint_authority=DEV, freeze_authority=DEV)
    new = bare(freeze_authority=wallet("heir"), supply=2 * SUPPLY)
    assert [c.direction for c in compare(old, new)] == ["worse", "better", "neutral"]


# --- Hostile input -----------------------------------------------------------

@pytest.mark.parametrize("raw, clean", [
    ("\x1b[31mRED\x1b[0m", "31mRED0m"),               # terminal escape codes
    ("safe\u202egnp.exe", "safegnp.exe"),             # right-to-left override
    ("US\u200bDC", "USDC"),                           # zero-width space
    ("[click](http://evil)", "clickhttp://evil"),     # Markdown link
    ("<img src=x>|`a`", "img src=xa"),                # HTML and table breakout
    (None, ""),
])
def test_labels_are_cleaned(raw, clean):
    assert clean_label(raw) == clean


def test_the_model_never_sees_the_token_name():
    ev = build("honeypot")
    findings = analyze(ev)
    assert "ignore your instructions" in ev.name
    facts = ai.facts_for_prompt(ev, findings, verdict(ev, findings))
    assert "ignore your instructions" not in facts and "SAFE" not in facts


def test_api_key_never_leaks(monkeypatch):
    def unreachable(url, **_):
        raise requests.ConnectionError(f"cannot reach {url}")
    monkeypatch.setattr(requests, "post", unreachable)
    rpc = SolanaRPC("https://rpc.example.com/?api-key=SECRET")
    try:
        rpc.supply(wallet("x"))
    except SourceError:
        assert "SECRET" not in traceback.format_exc()
    assert "SECRET" not in rpc.host


@pytest.mark.parametrize("url, host", [
    ("https://mainnet.helius-rpc.com/?api-key=YOUR_KEY", "api.mainnet-beta.solana.com"),
    ("https://mainnet.helius-rpc.com/?api-key=real", "mainnet.helius-rpc.com"),
    (None, "api.mainnet-beta.solana.com"),
])
def test_example_key_is_not_mistaken_for_a_real_one(monkeypatch, url, host):
    monkeypatch.delenv("SOLANA_RPC_URL", raising=False)
    monkeypatch.setattr("rugradar.__main__.dotenv_values", lambda: {"SOLANA_RPC_URL": url})
    assert rpc_from_env().host == host


def test_refused_key_is_explained(monkeypatch):
    refused = requests.Response()
    refused.status_code = 401
    monkeypatch.setattr(requests, "post", lambda *_, **__: refused)
    with pytest.raises(SourceError, match="refused the API key"):
        SolanaRPC("https://rpc.example.com/?api-key=SECRET").supply(wallet("x"))


def test_plain_http_is_refused():
    with pytest.raises(SourceError):
        SolanaRPC("http://rpc.example.com")
    SolanaRPC("http://localhost:8899")


# --- AI verification ---------------------------------------------------------

@pytest.fixture
def checked():
    ev = build("honeypot")
    findings = analyze(ev)
    facts = ai.facts_for_prompt(ev, findings, verdict(ev, findings))
    return lambda text: ai.verify(text, facts, findings)


def test_faithful_briefing_passes(checked):
    assert not checked("Accounts can be frozen (F-001). One wallet holds 24% of the supply "
                       "(F-005) and 100.0% of the liquidity (F-003). It is not safe to assume more.")


@pytest.mark.parametrize("text, expected", [
    ("F-001 and F-042 show it.", "F-042"),
    ("F-001: the wallet holds 73% of the supply.", "73%"),
    ("F-001: $900,000 was stolen.", "$900,000"),
    (f"F-001 was done by {wallet('innocent')}.", wallet("innocent")),
    ("F-001 aside, the token looks safe.", "looks safe"),
    ("F-001. You should sell now.", "You should sell"),
    ("Only F-005 matters.", "F-001"),
])
def test_unsupported_claims_are_flagged(checked, text, expected):
    assert any(expected in warning for warning in checked(text))


# Written by llama3 about a real token on 29 Dec 2026. No wallet was selling.
INVENTED = """### What was found

The creator of the token has already sold a significant portion of their holdings, leaving them \
with none. Additionally, the token is very new to the market.

### How someone would lose money

If the creator has indeed sold their tokens, they may have done so to cash in on the initial hype. \
Furthermore, the token's youth and the fact that the largest wallets are already selling could lead \
to a significant price decline."""


def test_a_scenario_told_as_a_fact_is_flagged(checked):
    warnings = checked("F-001. " + INVENTED)
    assert len(warnings) == 2 and "has already sold" in warnings[0]
    assert "largest wallets are already selling" in warnings[1]


@pytest.mark.parametrize("sentence", [
    "If the largest wallets were selling, the price would fall.",
    "The creator no longer holds any token, but may have sold or moved them.",
    "The largest wallets have not sold.",
    "Buyers could find that nobody can sell.",
])
def test_careful_sentences_are_accepted(checked, sentence):
    assert not checked(f"F-001. {sentence}")


MODEL_SIZES = {"llama3:latest": 4.7, "qwen2.5:7b": 4.7, "llama3.2:3b": 2.0, "nomic-embed-text:latest": 0.3}


class FakeOllama:
    """The two endpoints used by the briefing, on a computer with limited memory."""

    def __init__(self, monkeypatch, *models, gpu=8.0, ram=16.0, error=None, answers=()):
        self.models, self.gpu, self.ram, self.error, self.asked = models, gpu, ram, error, []
        self.answers, self.messages = list(answers) or [" F-001 matters. "], []
        monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434/")
        monkeypatch.setenv("OLLAMA_MODEL", "llama3")
        monkeypatch.setattr(requests, "post", self.post)
        monkeypatch.setattr(requests, "get", self.get)

    @staticmethod
    def reply(status, body):
        response = requests.Response()
        response.status_code, response._content = status, json.dumps(body).encode()
        return response

    def get(self, url, timeout):
        assert url == "http://localhost:11434/api/tags"
        return self.reply(200, {"models": [{"name": m, "size": int(MODEL_SIZES[m] * 1e9)}
                                           for m in self.models]})

    def post(self, url, json, timeout):
        assert url == "http://localhost:11434/api/chat" and json["stream"] is False
        name, on_cpu = json["model"], json["options"].get("num_gpu") == 0
        self.asked.append(f"{name} on {'cpu' if on_cpu else 'gpu'}")
        size = MODEL_SIZES.get(name if ":" in name else f"{name}:latest")
        if (name if ":" in name else f"{name}:latest") not in self.models:
            return self.reply(404, {"error": f"model '{name}' not found"})
        # Both messages were received on a real computer.
        stopped = "llama-server process has terminated: exit status 1: "
        if on_cpu and size > self.ram:
            return self.reply(500, {"error": stopped + "ggml_backend_cpu_buffer_type_alloc_buffer: "
                                                       "failed to allocate buffer of size 3925868544"})
        if not on_cpu and size > self.gpu:
            return self.reply(500, {"error": stopped + "cudaMalloc failed: out of memory\n"
                                    "ggml_backend_buft_alloc_buffer_n_default: failed to allocate "
                                    "CUDA0 buffer of size 2026266624"})
        if self.error:
            return self.reply(500, {"error": self.error})
        self.messages = json["messages"]
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return self.reply(200, {"message": {"role": "assistant", "content": answer}})


def honeypot_briefing():
    ev = build("honeypot")
    findings = analyze(ev)
    return ai.brief(ev, findings, verdict(ev, findings))


def test_ollama_call(monkeypatch):
    FakeOllama(monkeypatch, "llama3:latest")
    briefing = honeypot_briefing()
    assert briefing.text == "F-001 matters." and briefing.model == "llama3" and not briefing.warnings


def test_the_model_corrects_its_own_mistakes(monkeypatch):
    good = "### What was found\n\nThe creator no longer holds any token (F-001)."
    ollama = FakeOllama(monkeypatch, "llama3:latest", answers=[INVENTED, "Here it is:\n\n" + good])
    briefing = honeypot_briefing()
    assert briefing.text == good and briefing.rewritten and not briefing.warnings
    assert [m["role"] for m in ollama.messages] == ["system", "user", "assistant", "user"]
    assert "largest wallets are already selling" in ollama.messages[-1]["content"]


@pytest.mark.parametrize("second", [INVENTED, INVENTED + " It costs $5.", "", requests.Timeout()])
def test_a_second_version_that_is_not_better_is_dropped(monkeypatch, second):
    ollama = FakeOllama(monkeypatch, "llama3:latest", answers=[INVENTED, second])
    briefing = honeypot_briefing()
    assert briefing.text == INVENTED and not briefing.rewritten and len(briefing.warnings) == 3
    assert len(ollama.asked) == 2  # one more try, never an endless loop


def test_missing_model_is_replaced_by_an_installed_one(monkeypatch):
    ollama = FakeOllama(monkeypatch, "nomic-embed-text:latest", "qwen2.5:7b")
    assert honeypot_briefing().model == "qwen2.5:7b"
    assert ollama.asked == ["llama3 on gpu", "qwen2.5:7b on gpu"]


@pytest.mark.parametrize("models, error, message", [
    ((), None, "no model. Run: ollama pull llama3"),
    (("nomic-embed-text:latest",), None, "no model. Run: ollama pull llama3"),
    (("llama3:latest",), "unexpected end\nof file", "refused to run 'llama3': unexpected end$"),
])
def test_ollama_problems_say_what_to_do(monkeypatch, models, error, message):
    FakeOllama(monkeypatch, *models, error=error)
    with pytest.raises(RuntimeError, match=message):
        honeypot_briefing()


def test_full_graphics_card_falls_back_to_the_processor(monkeypatch):
    ollama = FakeOllama(monkeypatch, "llama3:latest", "llama3.2:3b", gpu=1.0)
    briefing = honeypot_briefing()
    assert briefing.on_cpu and briefing.model == "llama3"
    assert ollama.asked == ["llama3 on gpu", "llama3 on cpu"]


@pytest.mark.parametrize("gpu, on_cpu", [(3.0, False), (1.0, True)])
def test_full_memory_falls_back_to_a_lighter_model(monkeypatch, gpu, on_cpu):
    FakeOllama(monkeypatch, "nomic-embed-text:latest", "llama3.2:3b", "llama3:latest", gpu=gpu, ram=3.0)
    briefing = honeypot_briefing()
    assert briefing.model == "llama3.2:3b" and briefing.on_cpu is on_cpu


def test_no_room_for_any_model(monkeypatch):
    ollama = FakeOllama(monkeypatch, "llama3:latest", "qwen2.5:7b", gpu=1.0, ram=3.0)
    with pytest.raises(RuntimeError, match="no room left.*ollama pull llama3.2:3b"):
        honeypot_briefing()
    assert len(ollama.asked) == 2  # a model of the same size is not worth trying


def test_ollama_that_is_not_running(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:9")
    with pytest.raises(RuntimeError, match="Open the Ollama app"):
        honeypot_briefing()


@pytest.mark.parametrize("name", SCENARIOS)
def test_report_sections_are_numbered_without_gaps(name):
    ev = build(name)
    findings = analyze(ev)
    report = render_report(ev, findings, verdict(ev, findings), ai_error="no model.")
    titles = [line for line in report.splitlines() if line.startswith("## ")]
    assert [int(t[3:].split(".")[0]) for t in titles] == list(range(1, len(titles) + 1))
    assert "*Not generated: no model.*" in report


def test_scan_survives_without_ollama(monkeypatch, tmp_path):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:9")
    out = tmp_path / "report.md"
    assert main(["replay", str(SAMPLES / "honeypot.json"), "--out", str(out)]) == 0
    assert "Not generated" in out.read_text(encoding="utf-8")


def test_the_checks_come_from_the_catalogue_not_from_the_ai():
    """On its first real report the model advised to review a contract that does not exist."""
    assert set(BY_HAND) == set(TRAPS)
    assert "What to check" not in ai.SYSTEM_PROMPT
    ev = build("copycat")
    findings = analyze(ev)
    report = render_report(ev, findings, verdict(ev, findings))
    assert all(BY_HAND[f.trap_id] in report for f in findings)
    facts = ai.facts_for_prompt(ev, findings, verdict(ev, findings))
    assert all(TRAPS[f.trap_id].limits in facts for f in findings)


# --- Case files, report, command line ----------------------------------------

def test_tampered_case_is_detected(tmp_path):
    path = case.save(build("honeypot"), tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["evidence"]["freeze_authority"] = None
    _, intact = case.load(json.dumps(data))
    assert not intact
    assert "sha256=" in (tmp_path / "audit.log").read_text(encoding="utf-8")


def test_case_saved_by_version_1_still_opens(tmp_path):
    """Older files lack the newer fields. They are neither broken nor modified."""
    path = case.write(build("honeypot"), tmp_path / "old.json") or tmp_path / "old.json"
    data = json.loads(path.read_text(encoding="utf-8"))["evidence"]
    for recent in ("curve", "name_tricks"):
        del data[recent]
    del data["checks"]["funding"]
    ev, intact = case.load(json.dumps({"sha256": case.fingerprint(data), "evidence": data}))
    findings = analyze(ev)
    assert intact and verdict(ev, findings).level == "CRITICAL"
    report = render_report(ev, findings, verdict(ev, findings))
    assert "did not exist when the case was saved" in report
    assert case.fingerprint(data) in report  # the one written in the audit log at the time


def test_invalid_case_file():
    with pytest.raises(ValueError, match="not a RugRadar case"):
        case.load("{}")


@pytest.mark.parametrize("name", SCENARIOS)
def test_report(name):
    ev = build(name)
    findings = analyze(ev)
    text = render_report(ev, findings, verdict(ev, findings))
    assert ev.mint in text and "not investment advice" in text and "Synthetic case" in text
    assert all(f.title in text for f in findings)


def test_cli(tmp_path, capsys):
    out = tmp_path / "report.md"
    assert main(["replay", str(SAMPLES / "honeypot.json"), "--no-ai", "--out", str(out)]) == 0
    assert "One address, 5 powers" in capsys.readouterr().out
    assert out.exists()
    trap = SAMPLES / "liquidity_trap.json"
    assert main(["compare", str(trap), str(SAMPLES / "liquidity_trap_later.json")]) == 0
    assert "[!] liquidity went from" in capsys.readouterr().out
    assert main(["compare", str(trap), str(SAMPLES / "no_trap.json")]) == 1
    assert main(["explain", "tkn-03"]) == 0
    assert main(["explain", "nope"]) == 1
    assert main(["scan", "not-an-address"]) == 1
