"""Aircraft as listed in the AESA registry."""

from pydantic import BaseModel, ConfigDict, model_validator


class Aircraft(BaseModel):
    """An aircraft row from the AESA registry."""

    model_config = ConfigDict(frozen=True)

    registration: str
    # None for AFI (amateur-built) rows, whose manufacturer column holds
    # builders' names: personal data that is never stored.
    manufacturer: str | None
    model_raw: str
    serial_number: str | None
    engine_raw: str | None
    aircraft_class: str

    @model_validator(mode="after")
    def _afi_manufacturer_none(self) -> "Aircraft":
        # Registry classes read "AFI - AVION", "AFI - AUTOGIRO", etc.
        if self.aircraft_class.strip().upper().startswith("AFI") and self.manufacturer is not None:
            raise ValueError("manufacturer must be None for AFI aircraft classes")
        return self
