import pytest
from echo_core.domain.directive import InvalidAdNumberError, split_ad_number
from echo_core.domain.registration import InvalidRegistrationError, normalize_registration


@pytest.mark.parametrize("raw", ["EC-ABC", "ec-abc", " EC ABC ", "ECABC", "ec_abc"])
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


def test_ad_number_with_revision_suffix_is_split():
    assert split_ad_number("2019-0123R2") == ("2019-0123", 2)
    assert split_ad_number("US-2011-10-09") == ("US-2011-10-09", 0)


def test_ad_number_with_empty_revision_is_rejected():
    with pytest.raises(InvalidAdNumberError):
        split_ad_number("2019-0123R")
