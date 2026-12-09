"""Rules about airworthiness directive numbers."""


class InvalidAdNumberError(ValueError):
    """Exception raised for invalid airworthiness directive numbers."""


def split_ad_number(raw: str) -> tuple[str, int]:
    """
    Split an airworthiness directive (AD) number into base and revision.

    Args:
        raw: The raw AD number string.

    Returns:
        The base AD number and the revision as an integer.
    """
    if "R" in raw:
        base, _, revision = raw.rpartition("R")
        if not revision.isdigit():
            raise InvalidAdNumberError(f"Invalid AD number revision: {raw}")
        return base, int(revision)
    else:
        return raw, 0
