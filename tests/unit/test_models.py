from datetime import date

import pytest
from echo_core.domain.directive import split_ad_number
from echo_core.models.aircraft import Aircraft
from echo_core.models.directive import AirworthinessDirective
from echo_core.models.results import (
    AircraftIdentification,
    DirectiveMatch,
    DirectivesResult,
    ResolvedModel,
)
from pydantic import HttpUrl, ValidationError


def test_aircraft_is_immutable():
    aircraft = Aircraft(
        registration="EC-ABC",
        manufacturer="Cessna",
        model_raw="172",
        serial_number="12345",
        engine_raw="Piston",
        aircraft_class="Light",
    )
    with pytest.raises(ValidationError):
        aircraft.registration = "EC-XYZ"  # Attempt to modify an attribute


def test_aircraft_accepts_optional_fields():
    aircraft = Aircraft(
        registration="EC-ABC",
        manufacturer=None,
        model_raw="172",
        serial_number=None,
        engine_raw=None,
        aircraft_class="Light",
    )
    assert aircraft.manufacturer is None
    assert aircraft.serial_number is None
    assert aircraft.engine_raw is None


@pytest.fixture
def sample_airworthiness_directive():
    return AirworthinessDirective(
        ad_number="AD-2020-01",
        revision=1,
        document_type="AD",
        product_type="airframe",
        authority="EASA",
        original_authority=None,
        title="Test Directive",
        issue_date=date(2020, 1, 1),
        effective_date=None,
        status="active",
        superseded_by=None,
        adopted_by_easa=True,
        applies_to_model_ids=("model-1", "model-2"),
        tcds_number=None,
        applicability_depends_on_serial=False,
        source_url=HttpUrl("https://example.com"),
    )


def test_airworthiness_directive_is_immutable(sample_airworthiness_directive):
    with pytest.raises(ValidationError):
        sample_airworthiness_directive.ad_number = "AD-2020-02"  # Attempt to modify an attribute


def test_resolved_model_is_immutable():
    resolved_model = ResolvedModel(
        model_id="model-1", engine_model_id=None, method="exact", confidence=0.9
    )
    with pytest.raises(ValidationError):
        resolved_model.model_id = "model-2"  # Attempt to modify an attribute


def test_aircraft_identification_is_immutable():
    aircraft_id = AircraftIdentification(
        registration="EC-ABC",
        aircraft=None,
        resolved=None,
        unresolved_reason=None,
        data_as_of=date(2020, 1, 1),
    )
    with pytest.raises(ValidationError):
        aircraft_id.registration = "EC-XYZ"  # Attempt to modify an attribute


def test_directive_match_is_immutable(sample_airworthiness_directive):
    directive_match = DirectiveMatch(
        directive=sample_airworthiness_directive, match_basis="model", caveat=None
    )
    with pytest.raises(ValidationError):
        directive_match.match_basis = "serial"  # Attempt to modify an attribute


def test_directives_result_is_immutable():
    directives_result = DirectivesResult(
        model_ids=("model-1", "model-2"), matches=(), data_as_of=date(2020, 1, 1)
    )
    with pytest.raises(ValidationError):
        directives_result.model_ids = ("model-3",)  # Attempt to modify an attribute


def test_ad_number_with_revision_suffix_is_split():
    assert split_ad_number("2019-0123R2") == ("2019-0123", 2)
    assert split_ad_number("US-2011-10-09") == ("US-2011-10-09", 0)


def test_aircraft_requires_nullable_fields_to_be_passed():
    fields = {"registration": "EC-ABC", "model_raw": "172", "aircraft_class": "AFI"}
    with pytest.raises(ValidationError):
        Aircraft(**fields)
