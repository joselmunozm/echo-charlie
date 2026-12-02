"""The six typed tools from ADR-0002, stubbed over the invented fixtures.

Each returns a dict; LangChain serializes it to JSON for the model. Every
result carries `data_as_of`, and abstentions carry the exact Spanish phrase
the answer must repeat.
"""

import re
import sqlite3
from datetime import date, timedelta

from fixtures import AIRCRAFT, DATA_AS_OF, DIRECTIVES, IN_SLICE, REGULATIONS, source_url
from langchain_core.tools import tool

CANNOT_DETERMINE = "No se puede determinar"
NOT_COVERED = "Aún no cubierta"
REGISTRATION = re.compile(r"^EC-[A-Z]{2}[A-Z0-9]$")

_db = sqlite3.connect(":memory:", check_same_thread=False)
_db.execute("CREATE TABLE directive (ad_number TEXT, model_id TEXT, adopted INTEGER)")
_db.executemany(
    "INSERT INTO directive VALUES (?, ?, ?)",
    [
        (n, m, int(d["adopted_by_easa"]))
        for n, d in DIRECTIVES.items()
        for m in d["models"]
    ],
)


@tool
def identificar_aeronave(matricula: str) -> dict:
    """Resolve a Spanish registration (EC-XXX) to catalog model ids.

    estado is 'resuelta', 'no_resuelta' (cannot determine) or 'fuera_de_alcance'
    (not covered yet). Only 'resuelta' gives modelo_id and motor_id.
    """
    reg = matricula.strip().upper()
    row = AIRCRAFT.get(reg) if REGISTRATION.match(reg) else None
    base = {
        "matricula": reg,
        "data_as_of": DATA_AS_OF,
        "fuente": source_url("registro", reg),
    }
    if row is None or row[1] is None:
        return base | {
            "estado": "no_resuelta",
            "mensaje": f"{CANNOT_DETERMINE} la aeronave {reg}.",
        }
    if row[1] not in IN_SLICE:
        return base | {
            "estado": "fuera_de_alcance",
            "mensaje": f"{NOT_COVERED}: {reg} está fuera del conjunto ingerido.",
        }
    return base | {"estado": "resuelta", "modelo_id": row[1], "motor_id": row[2]}


@tool
def buscar_directivas(modelos: list[str], motor: str | None = None) -> dict:
    """List the EASA-adopted directives for catalog model ids (airframe and engine).

    Never returns non-adopted directives. match_basis 'model' means applicability
    depends on serial/part/modification and the answer must repeat the caveat.
    """
    ids = set(modelos) | ({motor} if motor else set())
    found = [
        {
            "numero": n,
            "titulo": d["title"],
            "fuente": source_url("ad", n),
            "match_basis": "model" if d["depends_on_serial"] else "exact",
        }
        for n, d in DIRECTIVES.items()
        if d["adopted_by_easa"] and ids & set(d["models"])
    ]
    return {"directivas": found, "data_as_of": DATA_AS_OF}


@tool
def leer_directiva(numero: str, seccion: str = "resumen") -> dict:
    """Read one directive: required action, effective date and compliance days."""
    d = DIRECTIVES.get(numero)
    if d is None or not d["adopted_by_easa"]:
        return {
            "numero": numero,
            "error": f"{numero} no existe o no está adoptada por EASA.",
            "data_as_of": DATA_AS_OF,
        }
    return {
        "numero": numero,
        "accion": d["action"],
        "fecha_efectiva": d["effective_date"],
        "dias_cumplimiento": d["compliance_days"],
        "fuente": source_url("ad", numero),
        "data_as_of": DATA_AS_OF,
    }


@tool
def consulta_sql(sql: str) -> dict:
    """Run one read-only SELECT on table directive(ad_number, model_id, adopted)."""
    # shortcut: prefix check only; the real guard is sqlglot (plan Task 16).
    if not sql.lstrip().upper().startswith("SELECT") or ";" in sql:
        return {
            "error": "Solo se permite una única sentencia SELECT.",
            "data_as_of": DATA_AS_OF,
        }
    return {"filas": _db.execute(sql).fetchall(), "data_as_of": DATA_AS_OF}


@tool
def buscar_normativa(texto: str) -> dict:
    """Search maintenance regulations by keywords; returns cited passages."""
    words = {w for w in re.findall(r"\w{6,}", texto.lower())}
    hits = [
        {"id": i, "texto": t, "fuente": source_url("normativa", i)}
        for i, t in REGULATIONS.items()
        if words & set(re.findall(r"\w{6,}", t.lower()))
    ]
    return {"pasajes": hits, "data_as_of": DATA_AS_OF}


@tool
def calcular_plazo(fecha: str, dias: int) -> dict:
    """Deadline = fecha (YYYY-MM-DD) + dias. Use it instead of computing dates."""
    return {
        "fecha_inicio": fecha,
        "dias": dias,
        "fecha_limite": (date.fromisoformat(fecha) + timedelta(days=dias)).isoformat(),
    }


ALL_TOOLS = [
    identificar_aeronave,
    buscar_directivas,
    leer_directiva,
    consulta_sql,
    buscar_normativa,
    calcular_plazo,
]
