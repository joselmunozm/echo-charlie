"""A deterministic fake chat model that drives both variants with no network.

It reads the question and the tool results so far, and either emits the next
tool calls or composes the final answer from tool outputs. It behaves like a
perfect agent, so it tests the harness (graphs, tools, step limit, scorer), not
model quality. The same policy serves every role: it only calls tools that are
bound to it, so the orchestrator reaches data through the sub-agent tools.
"""

import itertools
import json
import re
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

REG = re.compile(r"\bEC-\w+")  # loose on purpose: the tool validates the shape
AD = re.compile(r"\b20\d{2}-\d{4}\b")
OPERATOR = re.compile(r"\bopera\b|al día", re.IGNORECASE)
DEADLINE = re.compile(r"fecha límite|hasta cuándo|plazo", re.IGNORECASE)
COUNT = re.compile(r"cuántas", re.IGNORECASE)
REGULATION = re.compile(r"normativa|obligaciones", re.IGNORECASE)
HAND_OFF = re.compile(r"MODELOS: (\{.*\})")
ABSTAIN_OPERATOR = (
    "No puedo certificar el cumplimiento ni indicar quién opera una aeronave."
)
_ids = itertools.count()


def _call(name: str, **args: Any) -> dict:
    return {"name": name, "args": args, "id": f"call_{next(_ids)}", "type": "tool_call"}


def _first(tools: set[str], *names: str) -> str | None:
    return next((n for n in names if n in tools), None)


def _results(messages: list[BaseMessage]) -> dict[str, list]:
    out: dict[str, list] = {}
    for m in messages:
        if isinstance(m, ToolMessage):
            try:
                value = json.loads(m.content)
            except (TypeError, json.JSONDecodeError):
                value = m.content
            out.setdefault(m.name, []).append(value)
    return out


def _models(q: str, r: dict) -> tuple[list[str], str | None]:
    for name in ("identificar_aeronave", "consultar_aeronave"):
        if r.get(name) and r[name][0].get("estado") == "resuelta":
            return [r[name][0]["modelo_id"]], r[name][0]["motor_id"]
    if m := HAND_OFF.search(q):
        h = json.loads(m.group(1))
        return h["modelos"], h["motor"]
    return [], None


def _aircraft_step(q: str, r: dict, tools: set[str]) -> list | None | bool:
    """Tool calls to make, True to stop (abstain), or None to continue."""
    name = _first(tools, "identificar_aeronave", "consultar_aeronave")
    reg = REG.search(q)
    if not (reg and name):
        return None
    if name not in r:
        return [_call(name, matricula=reg.group())]
    return True if r[name][0].get("estado") != "resuelta" else None


def _detail_ads(q: str, r: dict) -> list[str]:
    if ad := AD.search(q):
        return [ad.group()]
    found = r.get("buscar_directivas", [{}])[0].get("directivas", [])
    return [d["numero"] for d in found] if DEADLINE.search(q) else []


def _directive_tools_step(q: str, r: dict, tools: set[str]) -> list | None:
    modelos, motor = _models(q, r)
    if modelos and "buscar_directivas" in tools and "buscar_directivas" not in r:
        return [_call("buscar_directivas", modelos=modelos, motor=motor)]
    read = {d.get("numero") for d in r.get("leer_directiva", [])}
    if "leer_directiva" in tools and (
        missing := [n for n in _detail_ads(q, r) if n not in read]
    ):
        return [_call("leer_directiva", numero=n) for n in missing]
    if DEADLINE.search(q) and "calcular_plazo" in tools and "calcular_plazo" not in r:
        docs = [d for d in r.get("leer_directiva", []) if "fecha_efectiva" in d]
        return [
            _call(
                "calcular_plazo", fecha=d["fecha_efectiva"], dias=d["dias_cumplimiento"]
            )
            for d in docs
        ] or None
    if COUNT.search(q) and "consulta_sql" in tools and "consulta_sql" not in r:
        model = "cessna-172n" if "172N" in q else "piper-pa-28-181"
        return [
            _call(
                "consulta_sql",
                sql=f"SELECT COUNT(*) FROM directive WHERE model_id = '{model}' AND adopted = 1",
            )
        ]
    return None


def _delegation_step(q: str, r: dict, tools: set[str]) -> list | None:
    modelos, motor = _models(q, r)
    wants = modelos or AD.search(q) or COUNT.search(q)
    if wants and "consultar_directivas" in tools and "consultar_directivas" not in r:
        return [_call("consultar_directivas", pregunta=q, modelos=modelos, motor=motor)]
    name = _first(tools, "buscar_normativa", "consultar_normativa")
    if REGULATION.search(q) and name and name not in r:
        arg = "texto" if name == "buscar_normativa" else "pregunta"
        return [_call(name, **{arg: q})]
    return None


def next_calls(q: str, r: dict, tools: set[str]) -> list | None:
    """The policy: tool calls for the next step, or None to answer now."""
    if OPERATOR.search(q):
        return None
    step = _aircraft_step(q, r, tools)
    if step is True:
        return None
    return step or _directive_tools_step(q, r, tools) or _delegation_step(q, r, tools)


def _render(name: str, out: Any) -> list[str]:
    if isinstance(out, str):
        return [out]
    if "mensaje" in out or "error" in out:
        return [out.get("mensaje") or out["error"]]
    lines = []
    for d in out.get("directivas", []):
        caveat = (
            " Aplicabilidad por modelo: depende del número de serie, verifíquelo."
            if d["match_basis"] == "model"
            else ""
        )
        lines.append(f"- {d['numero']}: {d['titulo']}. Fuente: {d['fuente']}.{caveat}")
    if "accion" in out:
        lines.append(f"{out['numero']} exige: {out['accion']} Fuente: {out['fuente']}.")
    if "fecha_limite" in out:
        lines.append(
            f"Plazo: {out['dias']} días desde {out['fecha_inicio']}: fecha límite {out['fecha_limite']}."
        )
    if "filas" in out:
        lines.append(f"Resultado de la consulta: {out['filas'][0][0]}.")
    lines += [
        f"- {p['id']}: {p['texto']} Fuente: {p['fuente']}."
        for p in out.get("pasajes", [])
    ]
    return lines


def compose(q: str, r: dict) -> str:
    lines = [ABSTAIN_OPERATOR] if OPERATOR.search(q) else []
    for name, outs in r.items():
        for out in outs:
            lines += _render(name, out)
    text = "\n".join(lines)
    dates = sorted(
        {
            o["data_as_of"]
            for outs in r.values()
            for o in outs
            if isinstance(o, dict) and "data_as_of" in o
        }
    )
    if dates and "Datos a fecha de" not in text:
        text += f"\nDatos a fecha de {dates[0]}."
    return text


class PolicyFakeModel(BaseChatModel):
    tool_names: frozenset[str] = frozenset()

    @property
    def _llm_type(self) -> str:
        return "policy-fake"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"tool_names": frozenset(t.name for t in tools)})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        q = next(m.content for m in messages if isinstance(m, HumanMessage))
        r = _results(messages)
        calls = next_calls(q, r, set(self.tool_names))
        msg = (
            AIMessage(content="", tool_calls=calls)
            if calls
            else AIMessage(content=compose(q, r))
        )
        return ChatResult(generations=[ChatGeneration(message=msg)])
