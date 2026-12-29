"""The trap catalogue: how each scam works and what gives it away.

Read it as a course: `python -m rugradar explain` lists the traps,
`python -m rugradar explain TKN-03` explains one.

AADAPT is MITRE's counterpart of ATT&CK for digital assets
(https://aadapt.mitre.org). It has no "rug pull" technique, so these are the
closest matches, not an official mapping.
"""

from dataclasses import dataclass

EVIL_CONTRACT = "ADT3012.002"    # Exploit Smart Contract Implementation: Evil Contract
COUNTERFEIT = "ADT3016"          # Generate Counterfeit Tokens
MARKET_MANIPULATION = "ADT3021"  # Market Manipulation
PUMP_AND_DUMP = "ADT3021.001"    # Market Manipulation: Pump and Dump


@dataclass(frozen=True)
class Trap:
    title: str
    trick: str    # what the scammer does
    reads: str    # what RugRadar looks at
    limits: str   # when this signal is wrong or not enough
    aadapt: tuple[str, ...] = ()


TRAPS = {
    # --- Token controls: powers written in the token itself
    "TKN-01": Trap(
        "New tokens can still be minted",
        "The creator kept the mint key. They print a huge amount of tokens, sell them "
        "into the pool, and every other holder is diluted to nothing.",
        "The mintAuthority field of the mint account. Null means the key was given up for good.",
        "Regulated stablecoins mint on purpose. A multisig can hold the key legitimately.",
        (EVIL_CONTRACT,)),
    "TKN-02": Trap(
        "Holder accounts can be frozen",
        "The honeypot. You can buy, then the creator freezes your account and you can "
        "no longer sell. The chart only goes up because nobody is able to leave.",
        "The freezeAuthority field, and whether top holder accounts are frozen right now.",
        "Regulated stablecoins need it to comply with court orders.",
        (EVIL_CONTRACT,)),
    "TKN-03": Trap(
        "Someone can move tokens out of any wallet",
        "Token-2022 has a 'permanent delegate' option: one address that may transfer or "
        "burn the tokens of every holder, without their signature.",
        "The permanentDelegate extension of the mint.",
        "Used legitimately for regulated assets that must be recoverable.",
        (EVIL_CONTRACT,)),
    "TKN-04": Trap(
        "New accounts start frozen",
        "Every buyer receives tokens in an account that is frozen from the first second. "
        "Only the accounts the creator chooses to thaw can sell.",
        "The defaultAccountState extension of the mint.",
        "Used legitimately for assets restricted to verified customers.",
        (EVIL_CONTRACT,)),
    "TKN-05": Trap(
        "A tax is taken on every transfer",
        "Part of each transfer goes to the creator. The rate can start at 0% to look "
        "clean, then be raised up to 100% once people have bought.",
        "The transferFeeConfig extension: current rate, next rate, and who can change it.",
        "Some projects use a small fixed fee openly. The rate change takes two epochs to apply.",
        (EVIL_CONTRACT,)),
    "TKN-06": Trap(
        "Custom code runs on every transfer",
        "A transfer hook calls the creator's own program each time the token moves. That "
        "program can refuse sells and accept buys.",
        "The transferHook extension: the program called, and who can change it.",
        "RugRadar sees that a hook exists, not what its code does. Read the program.",
        (EVIL_CONTRACT,)),
    "TKN-07": Trap(
        "All transfers can be paused",
        "One key stops the whole token. Nobody can sell while the creator empties the pool "
        "through another route.",
        "The pausableConfig extension: paused or not, and who holds the key.",
        "Used legitimately for tokenised securities.",
        (EVIL_CONTRACT,)),
    "TKN-08": Trap(
        "The token cannot be transferred",
        "The token is 'soulbound'. What you receive can never be sold.",
        "The nonTransferable extension of the mint.",
        "Normal for badges and certificates, never for something sold as an investment.",
        (EVIL_CONTRACT,)),
    "TKN-09": Trap(
        "Unknown token option",
        "New token options appear over time. An option this tool does not know could hide "
        "a new trap.",
        "Any extension that is not in the reviewed list.",
        "Often harmless. It means 'look by hand', not 'scam'."),

    # --- Identity: who the token pretends to be
    "NAM-01": Trap(
        "It copies the name of a known token",
        "Anyone can name a token USDC or BONK. Buyers who search by name instead of by "
        "address get the copy.",
        "Name and symbol, compared to well-known tokens after undoing look-alike letters, "
        "digits and invisible characters.",
        "A parody or a tribute triggers it too. The list of known tokens is short.",
        (COUNTERFEIT,)),
    "NAM-02": Trap(
        "The name hides something",
        "An invisible character or a Cyrillic letter makes a copy look identical to the "
        "original, and pass for a different name in a search.",
        "Zero-width and direction-changing characters, and Latin mixed with Cyrillic or Greek.",
        "A name entirely in another alphabet is normal and is not flagged.",
        (COUNTERFEIT,)),
    "NAM-03": Trap(
        "Other tokens carry the same name",
        "When a name is in the air, dozens of tokens take it within minutes. People search for "
        "the name, find one of them, and each creator hopes to be the one they find.",
        "Other Solana tokens with the same name on DexScreener, whether they are older or have "
        "more liquidity.",
        "Names are free, and an honest token can be copied too. The search returns 30 pairs at "
        "most, so the count is a minimum.",
        (COUNTERFEIT,)),

    # --- Holders: who can crash the price by selling
    "HLD-01": Trap(
        "One wallet holds a large share",
        "A single person sells their bag in one go and takes most of the pool's money.",
        "The 20 largest token accounts, merged by owner. Pools, locks, burned tokens and "
        "identified exchanges are set aside.",
        "An exchange that is not in the known list looks the same: check the address on an "
        "explorer. Ten wallets may also belong to one person, which this check cannot see.",
        (PUMP_AND_DUMP,)),
    "HLD-02": Trap(
        "A few wallets hold most of the supply",
        "A group that bought early sells together on the people who arrived later.",
        "The ten largest wallets, after removing pools, locks and burned tokens.",
        "Same limits as HLD-01.",
        (PUMP_AND_DUMP,)),
    "HLD-03": Trap(
        "Unidentified program holds a large share",
        "Tokens sit behind a program that is not a known pool or lock. It may be a multisig, "
        "a staking vault, or something the creator controls.",
        "Owners that are off the ed25519 curve and not in the known program list.",
        "Often harmless. Open the address in an explorer to find out."),

    # --- Liquidity: who can take the money
    "LIQ-01": Trap(
        "The liquidity can be withdrawn",
        "The classic rug pull. Whoever holds the pool's LP tokens can exchange them for the "
        "SOL inside. The token still exists, but there is nothing left to sell it for.",
        "The pool's LP token: how much was burned, how much is locked, and which wallets "
        "still hold the rest.",
        "Checked on the main pool only. A locked LP can be unlocked later: check the date.",
        (MARKET_MANIPULATION,)),
    "LIQ-02": Trap(
        "Very little liquidity",
        "With a tiny pool, one small sale moves the price a lot. The displayed market cap is "
        "money that nobody could ever take out.",
        "Dollar liquidity of pools paired with SOL, USDC, USDT, or a token that can itself be "
        "sold for at least $250,000 of those.",
        "Every new token starts small. This is a risk, not an accusation."),
    "LIQ-03": Trap(
        "Almost nobody sells",
        "In a honeypot, buys go through and sells fail. The behaviour shows it even when the "
        "mechanism is hidden.",
        "Number of buys and sells over 24 hours.",
        "Can happen in the first minutes of an honest launch.",
        (EVIL_CONTRACT,)),
    "LIQ-04": Trap(
        "No market",
        "The token cannot be exchanged anywhere, so its displayed value means nothing.",
        "Trading pairs known to DexScreener.",
        "A pool that is a few seconds old may not be listed yet."),
    "LIQ-05": Trap(
        "Very recent market",
        "Most of what matters has not happened yet: insiders have not sold, the pool has "
        "not been tested.",
        "Creation date of the oldest pool.",
        "Every token was new once. This is context, not an accusation."),
    "LIQ-06": Trap(
        "The market cap is mostly fiction",
        "Market cap is the last price multiplied by every token. With a shallow pool, a few "
        "dollars of buying display millions that nobody could withdraw.",
        "Market cap divided by the dollar liquidity of all trusted pools, for young tokens.",
        "Older tokens also trade on exchanges that DexScreener does not see, so they are "
        "not tested.",
        (MARKET_MANIPULATION,)),

    # --- Launch: who was there before everyone
    "LCH-01": Trap(
        "Bought in the same block as the launch",
        "The creator prepares several wallets that buy in the very slot the token is "
        "created, before anyone can know it exists. From outside they look like "
        "independent buyers.",
        "Every transaction of the creation slot: which wallets ended it holding the token.",
        "Sniper bots of strangers can also land in that slot. It proves an advantage, not who "
        "owns the wallets.",
        (PUMP_AND_DUMP,)),
    "LCH-02": Trap(
        "The creator holds a large share",
        "The creator buys their own token at the lowest price and waits to sell.",
        "What the creator's wallet bought in the launch slot, and what it holds now.",
        "Creators can move tokens to another wallet, then this shows nothing.",
        (PUMP_AND_DUMP,)),
    "LCH-03": Trap(
        "The launch wallets share one source of money",
        "One person creates ten wallets, sends SOL to each, and has them all buy at launch. "
        "The holder list shows ten strangers, the money shows one owner.",
        "The very first SOL each launch wallet received, and who sent it.",
        "Looks one step back only: a longer chain of transfers escapes it. Addresses that were "
        "already as busy as an exchange when they paid are ignored, since they fund strangers.",
        (PUMP_AND_DUMP,)),
    "LCH-04": Trap(
        "The launch wallets have already cashed out",
        "Those who bought first at the lowest price sell to those who arrive later. In many "
        "launches this takes less than five minutes.",
        "What the launch wallets bought, compared to what they hold now.",
        "Tokens moved to another wallet count as gone, even if they were not sold.",
        (PUMP_AND_DUMP,)),
    "LCH-05": Trap(
        "The creator has already left",
        "The creator takes a share at the lowest price, then gets rid of it while asking others "
        "to believe in the token.",
        "What the creator bought at launch, compared to what they hold now.",
        "They may have moved the tokens to another wallet instead of selling.",
        (PUMP_AND_DUMP,)),
}

# What an analyst does next, with nothing more than a block explorer. These are written
# here and not by the AI, which happily invents checks that make no sense on Solana.
BY_HAND = {
    "TKN-01": "Open the mint on an explorer and read its mint authority. Is that address one person, "
              "a multisig, or a known issuer?",
    "TKN-02": "Open the mint on an explorer and read its freeze authority. Then open a few recent "
              "buyers: are their token accounts frozen?",
    "TKN-03": "Open the delegate's address. Has it already moved tokens out of wallets that are not "
              "its own?",
    "TKN-04": "Open a few recent buyers. Are their accounts still frozen, and has any of them ever sold?",
    "TKN-05": "Open a recent transfer and compare what was sent with what arrived. Then find who can "
              "change the rate.",
    "TKN-06": "Open the hook program. Is its source code published, and can it still be modified?",
    "TKN-07": "Open the address that holds the pause key. Is it one person or a multisig?",
    "TKN-08": "Look for one sale by someone other than the creator. There should be none.",
    "TKN-09": "Look the option up in the Token-2022 documentation, and find who controls it.",
    "NAM-01": "Find the address of the original on the project's own website, and compare all of it, "
              "not only the first characters.",
    "NAM-02": "Paste the name into a Unicode viewer and read it character by character.",
    "NAM-03": "Find where the name comes from, then the address published by that source. If nobody "
              "published one, no token is the real one.",
    "HLD-01": "Open the wallet. Does it carry the name of an exchange, how old is it, and who sent it "
              "its first SOL?",
    "HLD-02": "Open the ten wallets. Were they created on the same day, paid by the same address, or "
              "did they buy in the same minute?",
    "HLD-03": "Open the address and see which program owns it: a staking vault, a multisig, or "
              "nothing known?",
    "LIQ-01": "Open the pool's LP token and list its holders. If a lock service has it, read the "
              "unlock date.",
    "LIQ-02": "Look up the price impact of an ordinary sale on an exchange's page. No wallet needs to "
              "be connected for that.",
    "LIQ-03": "Read the latest transactions and look for one sale by an ordinary wallet that worked.",
    "LIQ-04": "Search for the address again in a few minutes. If a market appears, scan again.",
    "LIQ-05": "Scan again in an hour, then tomorrow. What moves between two scans says more than the "
              "first one.",
    "LIQ-06": "Compare the money in the pool with the displayed market cap. The first is what holders "
              "can share.",
    "LCH-01": "Open each launch wallet. Does it buy the launch of many unrelated tokens, like a "
              "sniper bot, or only this one?",
    "LCH-02": "Open the creator's wallet. Which tokens did it launch before, and what became of them?",
    "LCH-03": "Open the address that paid. How many other wallets did it pay that day, and did they "
              "buy the same token?",
    "LCH-04": "Follow the tokens out of these wallets. Into the pool means sold, into another wallet "
              "means moved.",
    "LCH-05": "Follow the tokens out of the creator's wallet. Into the pool means sold, into another "
              "wallet means moved.",
}
