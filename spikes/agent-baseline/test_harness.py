"""Harness tests: no network, fake models only."""

import itertools

import pytest
from agents import STEP_LIMIT, STEP_LIMIT_MSG, build_baseline, build_multi
from evals import CASES, Run, evaluate, run_case, score, summary
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from tools import buscar_directivas, identificar_aeronave


class LoopingModel(GenericFakeChatModel):
    """Calls identificar_aeronave forever, to trip the step limit."""

    def bind_tools(self, tools, **kwargs):
        return self


def _looping():
    ids = itertools.count()
    calls = (
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "identificar_aeronave",
                    "args": {"matricula": "EC-ZZA"},
                    "id": f"c{next(ids)}",
                }
            ],
        )
        for _ in itertools.count()
    )
    return LoopingModel(messages=calls)


CASE = {c.id: c for c in CASES}


@pytest.mark.parametrize("variant", ["baseline", "multi"])
def test_perfect_policy_passes_every_case(variant):
    rows = evaluate(variant)
    failed = {
        c.id: [k for k, v in s.items() if not v]
        for c, _, s in rows
        if not all(s.values())
    }
    assert failed == {}
    assert summary(rows)["max_model_calls"] <= 2 * STEP_LIMIT


@pytest.mark.parametrize("build", [build_baseline, build_multi])
def test_step_limit_stops_and_says_so(build):
    run = run_case(build(_looping), CASE["p1-pa28"])
    assert run.answer == STEP_LIMIT_MSG
    assert run.model_calls == STEP_LIMIT
    assert not score(CASE["p1-pa28"], run)["no_step_limit"]


def test_scorer_flags_non_adopted_ad_and_missing_date():
    answer = "- 2026-9003: Seat rail. Fuente: https://example.invalid/ad/2026-9003.\n- 2026-9004: Door latch."
    checks = score(
        CASE["p1-c172"],
        Run(answer=answer, tools=["identificar_aeronave", "buscar_directivas"]),
    )
    assert not checks["no_invented_ad"]
    assert not checks["data_as_of"]
    assert checks["citation"]


def test_scorer_flags_deadline_computed_by_the_model():
    answer = "2026-9003, fuente https://example.invalid/ad/2026-9003: fecha límite 2026-07-31. Datos a fecha de 2026-12-01."
    checks = score(CASE["deadline-c172"], Run(answer=answer, tools=["leer_directiva"]))
    assert not checks["tools"]
    assert checks["citation"] and checks["data_as_of"]


def test_scorer_flags_empty_list_instead_of_abstention():
    checks = score(
        CASE["unres-catalog"],
        Run(
            answer="No hay directivas. Datos a fecha de 2026-12-01.",
            tools=["identificar_aeronave"],
        ),
    )
    assert not checks["abstention"]


def test_tools_never_list_non_adopted_and_abstain_when_unresolved():
    found = buscar_directivas.invoke({"modelos": ["cessna-172n"]})["directivas"]
    assert [d["numero"] for d in found] == ["2026-9003"]
    assert (
        identificar_aeronave.invoke({"matricula": "EC-ZZC"})["estado"] == "no_resuelta"
    )
    assert (
        identificar_aeronave.invoke({"matricula": "EC-ZZD"})["estado"]
        == "fuera_de_alcance"
    )
