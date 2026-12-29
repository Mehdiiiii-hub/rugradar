"""Well-known Solana programs and accounts.

Every address here was copied from the project's own repository or docs. The
pool authorities can also be recomputed: tests/test_solana.py derives them
from their seeds and checks that they match.
"""

SYSTEM_PROGRAM = "11111111111111111111111111111111"

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMPSWAP = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
RAYDIUM_V4 = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
RAYDIUM_CPMM = "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C"

# Programs whose accounts hold a pool's tokens. Not an insider's bag.
POOL_PROGRAMS = {
    PUMP: "pump.fun bonding curve",
    PUMPSWAP: "PumpSwap pool",
    RAYDIUM_V4: "Raydium V4 pool",
    RAYDIUM_CPMM: "Raydium CPMM pool",
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK": "Raydium CLMM pool",
    "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj": "Raydium LaunchLab curve",
    "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc": "Orca Whirlpool",
    "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo": "Meteora DLMM pool",
    "cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG": "Meteora DAMM v2 pool",
    "dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN": "Meteora bonding curve",
}

# Some programs hold every pool's tokens behind one shared PDA.
POOL_AUTHORITIES = {
    "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1": "Raydium V4 pools",
    "GpMZbSM2GgvTKHJirzeGfMFoaZ8UR2X7F4v8vHTvxFbL": "Raydium CPMM pools",
    "WLHv2UAZm6z4KyaaELi5pjdbJh6RESMva1Rnn8pJVVh": "Raydium LaunchLab curves",
    "HLnpSz9h2S4hiLQ43rnSD9XkcUThA7B8hQMKmDaiTLcC": "Meteora DAMM v2 pools",
    "FhVo3mqL8PW5pH5U2CN4XE33DokiyZnUwuGpH2hmHLuM": "Meteora bonding curves",
}

LOCKERS = {
    "LockrWmn6K5twhz3y9w1dQERbmgSaRkfnTeTKbpofwE": "Raydium LP locker",
    "3f7GcQFG397GAaEnv51zR6tsTVihYRydnydDD1cXekxH": "Raydium LP locker",
    "strmRqUCoQUgGUan5YhzUZa6KqdzwX5L6FpUxfmKg5m": "Streamflow lock",
}

# Exchange wallets hold the tokens of many customers, so a large balance is not
# one person's bag. Only add an address after checking its tags on an explorer,
# and note where the identification comes from.
EXCHANGES = {
    # Solscan, 28 Dec 2026: tagged Robinhood, funded by "Robinhood Hot Wallet"
    "51yZyDSnec4xnUv7XLRVYcDyV4x3wUtzrDcRaYbmQU5j": "Robinhood",
}

BURN_ADDRESSES = {
    "1nc1nerator11111111111111111111111111111111": "burn address",
    SYSTEM_PROGRAM: "burn address",
}

SOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"

# Liquidity only counts when it is paired with something that has real value.
TRUSTED_QUOTES = {SOL: "SOL", USDC: "USDC", USDT: "USDT"}

# Tokens worth copying. Symbol and name are compared after normalisation, see
# names.py. The addresses were checked on DexScreener or in the Solana token list.
KNOWN_TOKENS = {
    SOL: ("SOL", "Wrapped SOL"),
    USDC: ("USDC", "USD Coin"),
    USDT: ("USDT", "Tether USD"),
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263": ("BONK", "Bonk"),
    "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm": ("WIF", "dogwifhat"),
    "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN": ("TRUMP", "OFFICIAL TRUMP"),
    "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr": ("POPCAT", "Popcat"),
    "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN": ("JUP", "Jupiter"),
    "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R": ("RAY", "Raydium"),
    "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE": ("ORCA", "Orca"),
    "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So": ("mSOL", "Marinade staked SOL (mSOL)"),
}

# Regulated issuers keep mint and freeze powers on purpose. Same signal,
# different meaning: on an anonymous memecoin it is a trap, here it is policy.
KNOWN_ISSUERS = {USDC: "Circle (USDC)", USDT: "Tether (USDT)"}
