"""Rules about airworthiness directive numbers."""

EMERGENCY_SUFFIX = "-E"
LETTER_REVISION_MARK = "-Rev-"


class InvalidAdNumberError(ValueError):
    """Exception raised for invalid airworthiness directive numbers."""


def split_ad_number(raw: str) -> tuple[str, int]:
    """
    Split an airworthiness directive (AD) number into base and revision.

    A revision is a trailing "R" plus digits ("2019-0123R2", or
    "SE-1-142-R1" from the Swedish authority), or a Swedish letter
    revision ("SE-1-049-Rev-A" is revision 1). An emergency AD keeps its
    "-E" suffix on the base: "2007-0234R1-E" is ("2007-0234-E", 1).
    Any other "R" belongs to the number itself ("BR-2026-12-01",
    "G-2071-PRE80"), which then has revision 0.

    Args:
        raw: The raw AD number string.

    Returns:
        The base AD number and the revision as an integer.

    Raises:
        InvalidAdNumberError: If the number is empty.
    """
    if not raw or not raw.strip():
        raise InvalidAdNumberError("AD number cannot be empty.")

    raw = raw.strip()

    if raw.endswith(EMERGENCY_SUFFIX) and not raw.endswith(LETTER_REVISION_MARK + "E"):
        base, revision = _split_revision(raw.removesuffix(EMERGENCY_SUFFIX))
        return base + EMERGENCY_SUFFIX, revision
    return _split_revision(raw)


def _split_revision(number: str) -> tuple[str, int]:
    base, mark, letter = number.rpartition(LETTER_REVISION_MARK)
    if mark and base and len(letter) == 1 and "A" <= letter <= "Z":
        return base, ord(letter) - ord("A") + 1

    base, mark, digits = number.rpartition("R")
    # isascii() keeps out digits such as "²", which int() rejects.
    if (
        mark
        and base
        and digits.isascii()
        and digits.isdigit()
        and digits.isdigit()
        and (base[-1].isdigit() or base.endswith("-"))
    ):
        return base.removesuffix("-"), int(digits)
    return number, 0
