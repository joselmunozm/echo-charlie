"""Results returned by the aircraft and directive use cases."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from echo_core.models.aircraft import Aircraft
from echo_core.models.directive import AirworthinessDirective


class ResolvedModel(BaseModel):
    """Catalog model an aircraft resolves to, and how."""

    model_config = ConfigDict(frozen=True)

    model_id: str
    engine_model_id: str | None
    method: Literal["exact", "rule", "similarity", "llm_proposal", "manual"]
    confidence: float


class AircraftIdentification(BaseModel):
    """Output of identificar_aeronave: the aircraft and its model."""

    model_config = ConfigDict(frozen=True)

    registration: str
    aircraft: Aircraft | None
    resolved: ResolvedModel | None
    unresolved_reason: str | None
    data_as_of: date


class DirectiveMatch(BaseModel):
    """A directive that may apply to a model, with any caveat."""

    model_config = ConfigDict(frozen=True)

    directive: AirworthinessDirective
    match_basis: Literal["model"]
    caveat: str | None


class DirectivesResult(BaseModel):
    """Directives that may apply to a set of catalog models."""

    model_config = ConfigDict(frozen=True)

    model_ids: tuple[str, ...]
    matches: tuple[DirectiveMatch, ...]
    data_as_of: date
