"""Address maths, checked against real mainnet addresses.

The expected values come from the public docs of pump.fun, Raydium and Meteora.
If the curve check or the derivation were wrong, none of them would match.
"""

import pytest

from rugradar import programs
from rugradar.solana import b58decode, b58encode, find_pda, has_private_key, is_address

DAMM_V2 = "cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG"
METEORA_DBC = "dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN"
LAUNCHLAB = "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj"
LOCKER = "LockrWmn6K5twhz3y9w1dQERbmgSaRkfnTeTKbpofwE"
POOL = "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J"
COIN = "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump"


@pytest.mark.parametrize("seeds, program, expected", [
    ([b"global"], programs.PUMP, "4wTV1YmiEkRvAtNtsSGPtUrqRYQMe5SKy2uB4Jjaxnjf"),
    ([b"global_config"], programs.PUMPSWAP, "ADyA8hdefvWN2dbGGWFotbzWxrAvLW83WG6QCVXvJKqw"),
    ([b"pool-authority", b58decode(COIN)], programs.PUMP,
     "9XDYTfQKwW8sHPqnFdUreMmtmffmkHVPGTNV2e3LKxNW"),
    ([b"pool_lp_mint", b58decode(POOL)], programs.PUMPSWAP,
     "6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH"),
    ([b"amm authority"], programs.RAYDIUM_V4, "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1"),
    ([b"vault_and_lp_mint_auth_seed"], programs.RAYDIUM_CPMM,
     "GpMZbSM2GgvTKHJirzeGfMFoaZ8UR2X7F4v8vHTvxFbL"),
    ([b"vault_auth_seed"], LAUNCHLAB, "WLHv2UAZm6z4KyaaELi5pjdbJh6RESMva1Rnn8pJVVh"),
    ([b"lock_cp_authority_seed"], LOCKER, "3f7GcQFG397GAaEnv51zR6tsTVihYRydnydDD1cXekxH"),
    ([b"pool_authority"], DAMM_V2, "HLnpSz9h2S4hiLQ43rnSD9XkcUThA7B8hQMKmDaiTLcC"),
    ([b"pool_authority"], METEORA_DBC, "FhVo3mqL8PW5pH5U2CN4XE33DokiyZnUwuGpH2hmHLuM"),
])
def test_derivation_matches_mainnet(seeds, program, expected):
    address, _ = find_pda(seeds, program)
    assert address == expected
    assert not has_private_key(address)


@pytest.mark.parametrize("mint, bump", [
    ("Coyj3LtKn1BNSgWc9HsGK5SKoGfEoDaymig4wrN6pump", 255),
    ("3cLSxG6eXcCD9NSMawkhUcrvVCUC8KHKHMCxx6bhpump", 251),
])
def test_bonding_curve_bump_matches_pump_docs(mint, bump):
    assert find_pda([b"bonding-curve", b58decode(mint)], programs.PUMP)[1] == bump


def test_keypair_addresses_are_on_the_curve():
    assert has_private_key(programs.USDC)
    assert has_private_key(COIN)


def test_base58_round_trip():
    for address in (*programs.POOL_PROGRAMS, *programs.BURN_ADDRESSES, programs.USDT):
        assert len(b58decode(address)) == 32
        assert b58encode(b58decode(address)) == address


@pytest.mark.parametrize("text", ["", "hello", "0" * 44, programs.USDC[:-1] + "l", programs.USDC * 2])
def test_invalid_addresses_are_refused(text):
    assert not is_address(text)


def test_lp_offsets_follow_the_published_structs():
    from rugradar.collect import _LP_LAYOUTS
    key, disc = 32, 8
    # Pool: bump u8, index u16, creator, base, quote | lp_mint, 2 vaults | lp_supply
    pumpswap = disc + 1 + 2 + 3 * key
    # PoolState: config, creator, 2 vaults | lp_mint, 2 mints, 2 programs, observation, 5 x u8
    cpmm = disc + 4 * key
    # AmmInfo: 16 u64, fees 8 u64, state 144 bytes, 4 keys | lp_mint, 4 keys, 8 u64, owner
    v4 = 16 * 8 + 8 * 8 + 144 + 4 * key
    assert _LP_LAYOUTS == {
        programs.PUMPSWAP: (pumpswap, pumpswap + 3 * key),
        programs.RAYDIUM_CPMM: (cpmm, cpmm + 6 * key + 5),
        programs.RAYDIUM_V4: (v4, v4 + 5 * key + 8 * 8 + key),
    }
