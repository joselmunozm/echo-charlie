import pytest
from echo_core.domain.directive import InvalidAdNumberError, split_ad_number
from echo_core.domain.registration import InvalidRegistrationError, normalize_registration


@pytest.mark.parametrize(
    "raw",
    [
        "EC-ABC",
        "ec-abc",
        " EC ABC ",
        "ECABC",
        "ec_abc",
        "EC- A BC",
        "EC  ABC",
        "EC -ABC",
        "EC\tABC",
        "EC-\nABC",
    ],
)
def test_normalizes_spanish_registration(raw):
    assert normalize_registration(raw) == "EC-ABC"


@pytest.mark.parametrize("raw", ["EC-AB1", "ec-ab1", " EC AB1 ", "ECAB1", "ec_ab1"])
def test_normalizes_spanish_ultralight_registration(raw):
    assert normalize_registration(raw) == "EC-AB1"


@pytest.mark.parametrize(
    "raw", ["", "D-EABC", "EC-", "EC-ABCD", "EC-1AB", "EC-A12", "N12345", "EC-ÑAB"]
)
def test_rejects_non_spanish_or_malformed(raw):
    with pytest.raises(InvalidRegistrationError):
        normalize_registration(raw)


# Real numbers from the EASA Safety Publications Tool, 2026-12-09.
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2019-0123R2", ("2019-0123", 2)),
        ("CF-2026-09R2", ("CF-2026-09", 2)),
        ("F-2001-547-083R1", ("F-2001-547-083", 1)),
        ("US-2011-18-51R1", ("US-2011-18-51", 1)),
        ("BR-2010-06-03R1", ("BR-2010-06-03", 1)),
        ("ISR-I-24-2018-09-7R2", ("ISR-I-24-2018-09-7", 2)),
        ("ES-212-55-07R4", ("ES-212-55-07", 4)),
        ("SE-1-142-R1", ("SE-1-142", 1)),
        # Revision of an emergency AD: the "-E" stays with the base.
        ("2007-0234R1-E", ("2007-0234-E", 1)),
        # Swedish letter revisions: Rev-A is the first, Rev-B the next.
        ("SE-1-049-Rev-A", ("SE-1-049", 1)),
        ("SE-1-016-Rev-B", ("SE-1-016", 2)),
        # "-Rev-E" is letter revision 5, not an emergency suffix.
        ("SE-1-049-Rev-E", ("SE-1-049", 5)),
        # Surrounding spaces are ignored.
        (" 2019-0123R2 ", ("2019-0123", 2)),
    ],
)
def test_ad_number_with_revision_suffix_is_split(raw, expected):
    assert split_ad_number(raw) == expected


# An "R" elsewhere, or a suffix that is not a revision, is part of the
# number itself.
@pytest.mark.parametrize(
    "raw",
    [
        "2026-0232",
        "26-150",
        "US-2011-10-09",
        "BR-2026-12-01",
        "RU-2019-322-02",
        "ISR-I-32-25-01-7",
        "G-2071-PRE80",
        "2026-0226-E",
        "2013-0038-CN",
        "2026-0001-E-CN",
        "R1",
        # Made up: an "R" plus digits right after a letter is not a
        # revision.
        "XX-ABR1",
    ],
)
def test_ad_number_without_revision_suffix_is_kept_whole(raw):
    assert split_ad_number(raw) == (raw, 0)


@pytest.mark.parametrize("raw", ["", "   ", "\t\n"])
def test_empty_ad_number_is_rejected(raw):
    with pytest.raises(InvalidAdNumberError):
        split_ad_number(raw)
