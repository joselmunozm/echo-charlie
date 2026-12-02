"""The two variants under test, over the same tools.

- baseline: one agent with all six tools.
- multi: an orchestrator whose tools are three sub-agents (aircraft, directives,
  regulations), each with only its own tools ("agents as tools").

Both stop after STEP_LIMIT model calls per agent loop and say so.
"""

import json
from collections.abc import Callable

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from tools import (
    ALL_TOOLS,
    CANNOT_DETERMINE,
    buscar_directivas,
    buscar_normativa,
    calcular_plazo,
    consulta_sql,
    identificar_aeronave,
    leer_directiva,
)

STEP_LIMIT = 8  # model calls per agent loop (ADR-0002)
STEP_LIMIT_MSG = f"No pude terminar: alcancé el límite de {STEP_LIMIT} pasos."

RULES = (
    "Responde en español. Cita la fuente (URL) de cada directiva o pasaje y la fecha de los datos "
    "('Datos a fecha de AAAA-MM-DD', tomada de data_as_of). Nunca calcules fechas ni cuentas: usa "
    "las herramientas. Si una herramienta devuelve 'mensaje', repítelo literalmente y no listes "
    "directivas. Repite la advertencia cuando match_basis sea 'model'. Nunca certifiques el "
    "cumplimiento ni digas quién opera una aeronave."
)
PROMPTS = {
    "baseline": "ROL: baseline. Eres el copiloto de aeronavegabilidad. " + RULES,
    "orquestador": "ROL: orquestador. Delega en los agentes de aeronave, directivas y normativa; "
    "pasa al de directivas los modelo_id estructurados, nunca texto libre. " + RULES,
    "aeronave": "ROL: aeronave. Identifica la aeronave con identificar_aeronave. "
    + RULES,
    "directivas": "ROL: directivas. Busca, lee y calcula plazos de directivas. "
    + RULES,
    "normativa": "ROL: normativa. Busca y cita normativa de mantenimiento. " + RULES,
}

ModelFactory = Callable[[], BaseChatModel]


def _agent(make_model: ModelFactory, role: str, tools: list):
    return create_agent(
        make_model(),
        tools,
        system_prompt=PROMPTS[role],
        middleware=[
            ModelCallLimitMiddleware(run_limit=STEP_LIMIT, exit_behavior="error")
        ],
        name=role,
    )


def ask(agent, text: str, config: dict | None = None) -> list:
    """Run one agent loop; on the step limit, end with the explicit message."""
    try:
        return agent.invoke({"messages": [("user", text)]}, config)["messages"]
    except ModelCallLimitExceededError:
        return [AIMessage(content=STEP_LIMIT_MSG)]


def build_baseline(make_model: ModelFactory):
    return _agent(make_model, "baseline", ALL_TOOLS)


def build_multi(make_model: ModelFactory):
    aircraft = _agent(make_model, "aeronave", [identificar_aeronave])
    directives = _agent(
        make_model,
        "directivas",
        [buscar_directivas, leer_directiva, consulta_sql, calcular_plazo],
    )
    regulations = _agent(make_model, "normativa", [buscar_normativa])

    @tool
    def consultar_aeronave(matricula: str) -> dict:
        """Aircraft agent: registration -> structured {estado, modelo_id, motor_id} or abstention."""
        for m in reversed(ask(aircraft, matricula)):
            if isinstance(m, ToolMessage) and m.name == "identificar_aeronave":
                return json.loads(
                    m.content
                )  # structured hand-off, not the agent's prose
        return {
            "estado": "no_resuelta",
            "mensaje": f"{CANNOT_DETERMINE} la aeronave {matricula}.",
        }

    @tool
    def consultar_directivas(
        pregunta: str, modelos: list[str] | None = None, motor: str | None = None
    ) -> str:
        """Directives agent: answers about directives for structured model ids or an AD number."""
        hand_off = json.dumps({"modelos": modelos or [], "motor": motor})
        return ask(directives, f"{pregunta}\nMODELOS: {hand_off}")[-1].content

    @tool
    def consultar_normativa(pregunta: str) -> str:
        """Regulations agent: cited maintenance-regulation passages."""
        return ask(regulations, pregunta)[-1].content

    return _agent(
        make_model,
        "orquestador",
        [consultar_aeronave, consultar_directivas, consultar_normativa],
    )
