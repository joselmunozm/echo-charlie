"""Invented in-memory fixtures. Nothing here is real data.

Registrations EC-ZZx, AD numbers 2026-90xx and regulation ids NORM-FICT-x are
fictional on purpose, so they can never be mistaken for real records.
"""

DATA_AS_OF = "2026-12-01"
IN_SLICE = {"piper-pa-28-181", "cessna-172n"}

# registration -> (raw model, model_id or None, engine_id or None)
AIRCRAFT = {
    "EC-ZZA": ("PA-28-181", "piper-pa-28-181", "lycoming-o-360-a4m"),
    "EC-ZZB": ("172N", "cessna-172n", "lycoming-o-320-h2ad"),
    "EC-ZZC": ("XYZ-PROTO", None, None),  # in the registry, no catalog match
    "EC-ZZD": (
        "R44 II",
        "robinson-r44",
        "lycoming-io-540",
    ),  # helicopter, outside slice
    "EC-ZZ9": ("ULM-FICT", "ulm-fict", None),  # ultralight, outside slice
}

DIRECTIVES = {
    "2026-9001": {
        "title": "Wing spar inspection",
        "models": ["piper-pa-28-181"],
        "adopted_by_easa": True,
        "effective_date": "2026-03-01",
        "compliance_days": 100,
        "depends_on_serial": True,
        "action": "Inspect the main wing spar for corrosion and report findings.",
    },
    "2026-9002": {
        "title": "Fuel servo diaphragm replacement",
        "models": ["lycoming-o-360-a4m"],
        "adopted_by_easa": True,
        "effective_date": "2026-06-10",
        "compliance_days": 30,
        "depends_on_serial": False,
        "action": "Replace the fuel servo diaphragm with the improved part.",
    },
    "2026-9003": {
        "title": "Seat rail inspection",
        "models": ["cessna-172n"],
        "adopted_by_easa": True,
        "effective_date": "2026-02-01",
        "compliance_days": 180,
        "depends_on_serial": False,
        "action": "Inspect the pilot seat rails and stops for wear.",
    },
    "2026-9004": {  # foreign AD that EASA did not adopt: must never be listed
        "title": "Door latch modification (FAA origin)",
        "models": ["cessna-172n"],
        "adopted_by_easa": False,
        "effective_date": "2026-04-01",
        "compliance_days": 60,
        "depends_on_serial": False,
        "action": "Modify the door latch.",
    },
}

REGULATIONS = {
    "NORM-FICT-1": "Texto ficticio: el propietario mantiene un programa de mantenimiento aprobado.",
    "NORM-FICT-2": "Texto ficticio: la revisión de aeronavegabilidad se renueva cada 12 meses.",
    "NORM-FICT-3": "Texto ficticio: el cumplimiento de una directiva lo firma personal certificador.",
}


def source_url(kind: str, ident: str) -> str:
    return f"https://example.invalid/{kind}/{ident}"
