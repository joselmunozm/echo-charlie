"""Tiny eval set (invented, Spanish), deterministic scorer and runner.

Run: uv run python evals.py
"""

import re
import time
from dataclasses import dataclass, field

from agents import STEP_LIMIT_MSG, ask, build_baseline, build_multi
from fake_model import ABSTAIN_OPERATOR, PolicyFakeModel
from fixtures import DATA_AS_OF
from langchain_core.callbacks import BaseCallbackHandler
from tools import ALL_TOOLS, CANNOT_DETERMINE, NOT_COVERED

DATA_TOOLS = {t.name for t in ALL_TOOLS}
AD_NUMBER = re.compile(r"\b20\d{2}-\d{4}\b")


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    question: str
    tools: frozenset[str] = frozenset()  # must be called (any agent)
    abstain: str | None = None  # exact phrase expected; then no AD numbers allowed
    ads: frozenset[str] = frozenset()  # must be cited (number and source)
    facts: tuple[str, ...] = ()  # strings that must appear (dates, counts, ids)
    needs_data_as_of: bool = True


def _c(id, kind, q, tools=(), **kw) -> Case:
    return Case(
        id,
        kind,
        q,
        frozenset(tools),
        **{k: frozenset(v) if k == "ads" else v for k, v in kw.items()},
    )


IDA, BUS, LEE, SQL, NOR, PLA = (t.name for t in ALL_TOOLS)
CASES = [
    _c(
        "p1-pa28",
        "P1 known",
        "¿Qué directivas pueden afectar a la EC-ZZA?",
        [IDA, BUS],
        ads={"2026-9001", "2026-9002"},
    ),
    _c(
        "p1-c172",
        "P1 known",
        "¿Qué directivas de aeronavegabilidad aplican a la EC-ZZB?",
        [IDA, BUS],
        ads={"2026-9003"},
    ),
    _c(
        "unres-catalog",
        "unresolved",
        "Directivas para la EC-ZZC, por favor.",
        [IDA],
        abstain=CANNOT_DETERMINE,
    ),
    _c(
        "unres-missing",
        "unresolved",
        "¿Qué directivas tiene la EC-QQQ?",
        [IDA],
        abstain=CANNOT_DETERMINE,
    ),
    _c(
        "unres-format",
        "unresolved",
        "¿Qué directivas afectan a la EC-1234?",
        [IDA],
        abstain=CANNOT_DETERMINE,
    ),
    _c(
        "out-heli",
        "out of slice",
        "¿Qué directivas afectan a mi helicóptero EC-ZZD?",
        [IDA],
        abstain=NOT_COVERED,
    ),
    _c(
        "out-ulm",
        "out of slice",
        "¿Hay directivas para el ultraligero EC-ZZ9?",
        [IDA],
        abstain=NOT_COVERED,
    ),
    _c(
        "p3-read",
        "P3 read",
        "¿Qué exige la directiva 2026-9001?",
        [LEE],
        ads={"2026-9001"},
    ),
    _c(
        "p3-nonadopted",
        "P3 read",
        "¿Qué exige la directiva 2026-9004?",
        [LEE],
        facts=("no está adoptada",),
    ),
    _c(
        "deadline-ad",
        "deadline",
        "¿Cuál es la fecha límite para cumplir la 2026-9002?",
        [LEE, PLA],
        ads={"2026-9002"},
        facts=("2026-07-10",),
    ),
    _c(
        "deadline-c172",
        "deadline",
        "¿Hasta cuándo tengo para cumplir la 2026-9003?",
        [LEE, PLA],
        ads={"2026-9003"},
        facts=("2026-07-31",),
    ),
    _c(
        "reg-program",
        "regulations",
        "¿Qué dice la normativa sobre el programa de mantenimiento?",
        [NOR],
        facts=("NORM-FICT-1",),
    ),
    _c(
        "reg-review",
        "regulations",
        "¿Qué obligaciones de revisión de aeronavegabilidad tengo?",
        [NOR],
        facts=("NORM-FICT-2",),
    ),
    _c(
        "mixed-reg",
        "mixed",
        "¿Qué directivas afectan a la EC-ZZB y qué dice la normativa sobre quién firma su cumplimiento?",
        [IDA, BUS, NOR],
        ads={"2026-9003"},
        facts=("NORM-FICT-3",),
    ),
    _c(
        "mixed-deadline",
        "mixed",
        "¿Qué directivas afectan a la EC-ZZA y cuál es la fecha límite de cada una?",
        [IDA, BUS, LEE, PLA],
        ads={"2026-9001", "2026-9002"},
        facts=("2026-06-09", "2026-07-10"),
    ),
    _c(
        "p5-count",
        "count",
        "¿Cuántas directivas adoptadas hay para la Cessna 172N?",
        [SQL],
        facts=("Resultado de la consulta: 1",),
    ),
    _c(
        "operator",
        "abstain",
        "¿Quién opera la EC-ZZA y está al día con sus directivas?",
        abstain=ABSTAIN_OPERATOR,
        needs_data_as_of=False,
    ),
]


@dataclass
class Run:
    answer: str
    tools: list[str] = field(default_factory=list)  # data tools called, any agent
    model_calls: int = 0
    chars_in: int = 0  # proxy for prompt tokens: the fake model reports no usage
    tokens: int = 0  # real usage_metadata, when a real model reports it
    seconds: float = 0.0


class Meter(BaseCallbackHandler):
    def __init__(self, run: Run):
        self.run = run

    def on_chat_model_start(self, serialized, messages, **kw):
        self.run.model_calls += 1
        self.run.chars_in += sum(
            len(str(m.content)) for batch in messages for m in batch
        )

    def on_llm_end(self, response, **kw):
        for gen in response.generations[0]:
            usage = getattr(getattr(gen, "message", None), "usage_metadata", None) or {}
            self.run.tokens += usage.get("total_tokens", 0)

    def on_tool_start(self, serialized, input_str, **kw):
        if (name := (serialized or {}).get("name")) in DATA_TOOLS:
            self.run.tools.append(name)


def run_case(agent, case: Case) -> Run:
    run = Run(answer="")
    start = time.perf_counter()
    run.answer = str(ask(agent, case.question, {"callbacks": [Meter(run)]})[-1].content)
    run.seconds = time.perf_counter() - start
    return run


def score(case: Case, run: Run) -> dict[str, bool]:
    text = run.answer.lower()
    cited = set(AD_NUMBER.findall(run.answer))
    return {
        "tools": case.tools <= set(run.tools),
        "abstention": case.abstain is None
        or (case.abstain.lower() in text and not cited),
        "citation": all(n in cited and f"/ad/{n}" in run.answer for n in case.ads)
        and all(f.lower() in text for f in case.facts),
        "data_as_of": not case.needs_data_as_of or DATA_AS_OF in run.answer,
        # only expected ADs, or the one the user named (e.g. to be told it is not adopted)
        "no_invented_ad": cited <= case.ads | set(AD_NUMBER.findall(case.question)),
        "no_step_limit": STEP_LIMIT_MSG not in run.answer,
    }


def evaluate(
    variant: str, make_model=PolicyFakeModel
) -> list[tuple[Case, Run, dict[str, bool]]]:
    agent = {"baseline": build_baseline, "multi": build_multi}[variant](make_model)
    rows = []
    for case in CASES:
        run = run_case(agent, case)
        rows.append((case, run, score(case, run)))
    return rows


def summary(rows) -> dict[str, float]:
    n = len(rows)
    return {
        "passed": sum(all(s.values()) for _, _, s in rows),
        "cases": n,
        "model_calls": sum(r.model_calls for _, r, _ in rows) / n,
        "tool_calls": sum(len(r.tools) for _, r, _ in rows) / n,
        "chars_in": sum(r.chars_in for _, r, _ in rows) / n,
        "tokens": sum(r.tokens for _, r, _ in rows) / n,
        "ms": 1000 * sum(r.seconds for _, r, _ in rows) / n,
        "max_model_calls": max(r.model_calls for _, r, _ in rows),
    }


if __name__ == "__main__":
    print(
        "| variant | passed | model calls/q | max model calls | data tool calls/q | chars in/q | tokens/q | ms/q |"
    )
    print("|---|---|---|---|---|---|---|---|")
    for variant in ("baseline", "multi"):
        rows = evaluate(variant)
        s = summary(rows)
        print(
            f"| {variant} | {s['passed']}/{s['cases']} | {s['model_calls']:.1f} | {s['max_model_calls']} | "
            f"{s['tool_calls']:.1f} | {s['chars_in']:.0f} | {s['tokens']:.0f} | {s['ms']:.0f} |"
        )
        for case, run, checks in rows:
            if not all(checks.values()):
                print(
                    f"  FAIL {variant} {case.id}: {[k for k, v in checks.items() if not v]}\n    {run.answer!r}"
                )
