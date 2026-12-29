"""Read the token name like a phishing analyst reads a domain name.

A name costs nothing and proves nothing, so scams borrow a famous one. Three
tricks are looked for: the plain copy, the look-alike letter (a Cyrillic "а"
in "BОNK") and the invisible character that makes a copy pass for unique.
"""

import unicodedata

from rugradar.programs import KNOWN_TOKENS

# Invisible or direction-changing characters with no reason to be in a name.
# The zero-width joiner is left out: many emoji need it.
_HIDDEN = {*range(0x202A, 0x202F), *range(0x2066, 0x206A), 0x200B, 0x200C, 0x200E, 0x200F,
           0x2060, 0xFEFF, 0x00AD, *range(0xE0000, 0xE0080)}

# Letters and digits that read as a Latin letter.
_LOOKALIKES = str.maketrans({
    "а": "a", "в": "b", "с": "c", "ԁ": "d", "е": "e", "һ": "h", "н": "h", "і": "i", "ј": "j",
    "к": "k", "м": "m", "о": "o", "р": "p", "ѕ": "s", "т": "t", "у": "y", "х": "x",      # Cyrillic
    "α": "a", "β": "b", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ο": "o", "ρ": "p", "τ": "t",
    "υ": "u", "χ": "x",                                                                  # Greek
    "ı": "i", "ł": "l", "ø": "o", "0": "o", "1": "l", "$": "s",
})
_OTHER_ALPHABETS = ("CYRILLIC", "GREEK")


def skeleton(text: str) -> str:
    """Reduce a name to what the eye sees: "BОNK ", "b0nk" and "$BONK" are alike."""
    text = unicodedata.normalize("NFKD", text).casefold().lstrip("$ ")
    text = "".join(c for c in text if not unicodedata.combining(c)).translate(_LOOKALIKES)
    return "".join(c for c in text if c.isalnum())


def tricks(text: str | None) -> list[str]:
    """Signs that the raw name was built to deceive."""
    text = text or ""
    found = []
    if any(ord(c) in _HIDDEN for c in text):
        found.append("hidden characters")
    alphabets = {unicodedata.name(c, "").split(" ")[0] for c in text if c.isalpha()}
    if "LATIN" in alphabets and alphabets.intersection(_OTHER_ALPHABETS):
        found.append("look-alike letters from another alphabet")
    return found


def copied_token(mint: str, symbol: str, name: str) -> tuple[str, str] | None:
    """The known token this one imitates: (its symbol, its real mint)."""
    if mint in KNOWN_TOKENS:
        return None
    seen = {skeleton(symbol), skeleton(name)} - {""}
    for real_mint, labels in KNOWN_TOKENS.items():
        if seen.intersection(skeleton(label) for label in labels):
            return labels[0], real_mint
    return None
