"""Normalization of Spanish aircraft registrations."""

PREFIX_LENGTH = len("EC")
CANONICAL_LENGTH = len("EC-XXX")


class InvalidRegistrationError(ValueError):
    """Exception raised for invalid Spanish aircraft registrations."""


def normalize_registration(raw: str) -> str:
    """
    Normalize a Spanish aircraft registration to the canonical form.

    Args:
        raw: The raw registration string.

    Returns:
        The normalized registration string.

    Raises:
        InvalidRegistrationError: If the registration is not valid.
    """
    if not raw:
        raise InvalidRegistrationError("Registration cannot be empty.")

    # Remove whitespace and convert to uppercase
    normalized = raw.strip().upper()

    # Replace underscores with hyphens
    normalized = normalized.replace("_", "-")

    # Ensure it starts with "EC"
    if not normalized.startswith("EC"):
        raise InvalidRegistrationError(
            f"Invalid Spanish registration (must start with 'EC'): {raw}"
        )

    # If it doesn't have a hyphen after "EC", insert one
    if len(normalized) > PREFIX_LENGTH and normalized[PREFIX_LENGTH] != "-":
        normalized = normalized[:PREFIX_LENGTH] + "-" + normalized[PREFIX_LENGTH:]

    # Remove remaining whitespaces
    normalized = normalized.replace(" ", "")

    # Validate the format (EC- followed by 3 ASCII characters)
    if len(normalized) != CANONICAL_LENGTH or not normalized.startswith("EC-"):
        raise InvalidRegistrationError(
            f"Invalid Spanish registration (must be in the format 'EC-XXX'): {raw}"
        )

    suffix = normalized[3:]
    is_three_letters = all("A" <= char <= "Z" for char in suffix)
    is_two_letters_and_digit = (
        "A" <= suffix[0] <= "Z" and "A" <= suffix[1] <= "Z" and "0" <= suffix[2] <= "9"
    )
    if not (is_three_letters or is_two_letters_and_digit):
        raise InvalidRegistrationError(
            f"Invalid Spanish registration (must be in the format 'EC-XXX'): {raw}"
        )

    return normalized
