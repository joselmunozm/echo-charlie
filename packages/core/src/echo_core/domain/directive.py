"""Rules about airworthiness directive numbers."""


class InvalidAdNumberError(ValueError):
    """Exception raised for invalid airworthiness directive numbers."""


def split_ad_number(raw: str) -> tuple[str, int]:
    """
    Split an airworthiness directive (AD) number into base and revision.

    Only a trailing "R" plus digits is a revision ("2019-0123R2", or
    "SE-1-142-R1" from the Swedish authority). Any other "R" belongs to
    the number itself ("BR-2026-12-01", "G-2071-PRE80"), and numbers
    with other suffixes ("2007-0234R1-E", "SE-1-049-Rev-A") are kept
    whole with revision 0.

    Args:
        raw: The raw AD number string.

    Returns:
        The base AD number and the revision as an integer.

    Raises:
        InvalidAdNumberError: If the number is empty.
    """
    if not raw:
        raise InvalidAdNumberError("AD number cannot be empty.")

    base, marker, revision = raw.rpartition("R")
    # isascii() keeps out digits such as "²", which int() rejects.
    if marker and base and revision.isascii() and revision.isdigit():
        return base.removesuffix("-"), int(revision)
    return raw, 0
