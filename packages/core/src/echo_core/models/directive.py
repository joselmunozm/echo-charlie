"""Airworthiness directive model and its document types.

Meanings of the ``DocumentType`` values (glossary in docs/design.md):

AD: airworthiness directive, an authority order about a safety issue
    in an aircraft model.
EAD: emergency airworthiness directive.
PAD: proposed airworthiness directive, a draft open for comments.
SIB: safety information bulletin.
PSD and SD: listed next to the others in EASA's tool; meaning not
    verified yet.

AD and EAD are mandatory; PAD and SIB are not. Whether PSD and SD are
mandatory is not verified.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, HttpUrl

DocumentType = Literal["AD", "EAD", "PAD", "SIB", "PSD", "SD"]


class AirworthinessDirective(BaseModel):
    """One revision of an airworthiness directive or bulletin."""

    model_config = ConfigDict(frozen=True)

    ad_number: str
    revision: int
    document_type: DocumentType
    product_type: Literal["airframe", "engine", "propeller"]
    authority: Literal["EASA", "AESA"]
    original_authority: str | None
    title: str
    issue_date: date
    effective_date: date | None
    status: Literal["active", "superseded", "cancelled"]
    superseded_by: str | None
    adopted_by_easa: bool
    applies_to_model_ids: tuple[str, ...]
    tcds_number: str | None
    applicability_depends_on_serial: bool
    source_url: HttpUrl
