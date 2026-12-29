"""Solana address primitives in pure Python: base58, ed25519 curve check, PDAs.

This is what lets RugRadar tell a person from a program. A normal wallet
address is a point on the ed25519 curve, so a private key exists for it. A
program derived address (PDA) is chosen to be *off* the curve: no private key
can exist, only the program can move what it holds. A liquidity pool is a PDA,
a developer's wallet is not.
"""

import hashlib

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_INDEX = {char: value for value, char in enumerate(ALPHABET)}

_P = 2**255 - 19                                   # field prime of curve25519
_D = -121665 * pow(121666, -1, _P) % _P            # ed25519 curve constant
_PDA_MARKER = b"ProgramDerivedAddress"


def b58decode(text: str) -> bytes:
    number = 0
    for char in text:
        if char not in _INDEX:
            raise ValueError(f"invalid base58 character {char!r}")
        number = number * 58 + _INDEX[char]
    zeros = len(text) - len(text.lstrip("1"))
    return b"\0" * zeros + number.to_bytes((number.bit_length() + 7) // 8, "big")


def b58encode(raw: bytes) -> str:
    number, out = int.from_bytes(raw, "big"), ""
    while number:
        number, rest = divmod(number, 58)
        out = ALPHABET[rest] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\0"))) + out


def is_address(text: str) -> bool:
    """True if the text decodes to exactly 32 bytes."""
    if not 32 <= len(text) <= 44:
        return False
    try:
        return len(b58decode(text)) == 32
    except ValueError:
        return False


def bytes_on_curve(raw: bytes) -> bool:
    """True if these 32 bytes are a valid ed25519 point.

    The curve is -x² + y² = 1 + d·x²·y². The bytes give y, so x² can be
    computed. The point exists only if that x² is a square modulo P (Euler's
    criterion).
    """
    y = int.from_bytes(raw, "little") & ((1 << 255) - 1)
    x_squared = (y * y - 1) * pow(_D * y * y + 1, -1, _P) % _P
    return x_squared == 0 or pow(x_squared, (_P - 1) // 2, _P) == 1


def has_private_key(address: str) -> bool:
    """True if a private key can exist for this address (a wallet, not a PDA)."""
    return bytes_on_curve(b58decode(address))


def find_pda(seeds: list[bytes], program_id: str) -> tuple[str, int]:
    """Derive a program address the way the Solana runtime does.

    Try bump 255, 254, ... until the hash falls off the curve.
    """
    for bump in range(255, -1, -1):
        digest = hashlib.sha256(
            b"".join(seeds) + bytes([bump]) + b58decode(program_id) + _PDA_MARKER
        ).digest()
        if not bytes_on_curve(digest):
            return b58encode(digest), bump
    raise ValueError("no valid program address for these seeds")
