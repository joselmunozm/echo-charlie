# Spike: single-agent baseline vs multi-agent (December 2026)

Status: done · 2026-12-02 · throwaway code in `spikes/agent-baseline/` · input to [ADR-0002](../adr/0002-fixed-workflows-single-agent.md) (status unchanged: Proposed)

Terms (AD, ADR, P1/P3, p95…) are defined in the [glossary](../design.md#glossary). Two more used here:

- **Eval (evaluation set):** a fixed list of questions with expected outcomes, scored automatically.
- **LLM:** large language model.

## Question

Is a measured comparison "multi-agent scores X points better than a single agent with the same tools" feasible now, cheaply, and would it be informative? If yes, is it worth keeping the single-agent baseline in Phase 1?

## Setup

All data is invented: registrations `EC-ZZx`, ADs `2026-90xx`, regulation passages `NORM-FICT-x`. No registry rows, PDFs or names.

| Piece | File | What it is |
|---|---|---|
| Fixtures | `fixtures.py` | 5 aircraft (2 in slice, 1 without catalog match, 1 helicopter and 1 ultralight outside the slice), 4 ADs (one foreign AD **not adopted** by EASA), 3 regulation passages, `data_as_of = 2026-12-01` |
| Tools | `tools.py` | The six ADR-0002 tools as stubs: `identificar_aeronave`, `buscar_directivas`, `leer_directiva`, `consulta_sql` (in-memory SQLite), `buscar_normativa`, `calcular_plazo` |
| Variants | `agents.py` | **baseline**: one agent, all six tools. **multi**: an orchestrator whose tools are three sub-agents (aircraft, directives, regulations), each with only its own tools. Aircraft → directives hand-off is a structured `modelos: list[str]`, never free text |
| Step limit | `agents.py` | 8 model calls per agent loop; on the limit the answer is "No pude terminar: alcancé el límite de 8 pasos." |
| Eval | `evals.py` | 17 Spanish questions: P1 known aircraft (2), unresolved registration (3), outside the slice (2), P3 read (2, one about the non-adopted AD), deadline (2), regulations (2), mixed (2), count (1), operator/compliance abstention (1) |
| Scorer | `evals.py` | Deterministic checks per question: required tools called (any agent); exact abstention phrase and no AD number when abstaining; every expected AD cited with its source URL; expected facts (deadline dates, counts, passage ids); `data_as_of` present; no AD outside the expected set or the one the user named; step limit not hit |
| Fake model | `fake_model.py` | A deterministic "perfect agent" policy: reads the question and tool results, emits the next tool calls or composes the answer from tool outputs. No network |
| Tests | `test_harness.py` | 8 pytest tests: both variants pass all cases; step limit stops and says so (both variants); scorer catches a non-adopted AD, a missing `data_as_of`, a deadline computed without `calcular_plazo`, and an empty list instead of abstention |

Run it:

```bash
cd spikes/agent-baseline && uv sync && uv run pytest -q && uv run python evals.py
```

## Results (fake model only)

No real model was run: see [Real model run](#real-model-run). These numbers measure the harness and the **shape** of each design, not model quality.

| Variant | Passed | Model calls / question | Max model calls | Data tool calls / question | Prompt characters / question (proxy) | Time / question |
|---|---|---|---|---|---|---|
| baseline | 17/17 | 2.5 | 5 | 1.6 | 1,754 | 3 ms |
| multi | 17/17 | 4.9 | 10 | 1.6 | 3,502 | 4 ms |

"Prompt characters" counts message text sent to the model; a real model also receives each agent's tool schemas, so the real gap is likely larger (not measured). Time is fake-model overhead only and says nothing about real latency.

## Findings

1. **The comparison harness is cheap.** About 900 lines of Python after formatting, tests included, runs in 1 s, and almost all of it (tools, scorer, cases) is what Phase 1 Task 17 needs anyway.
2. **With perfect decisions both designs score the same (17/17).** The tools and the structured hand-off make the right answer reachable in both. So any score difference will come only from how a real model behaves (routing errors, lost citations when the orchestrator summarizes, abstention phrasing). The eval can show that difference only with a real model.
3. **Multi-agent roughly doubles model calls** (4.9 vs 2.5 per question; worst case 10 vs 5). This is structural: every delegation adds a sub-agent loop of at least two calls. On the OpenRouter free tier (50 requests per day, see below) that matters more than accuracy points.
4. **The step limit is per agent loop, not per question.** In the multi-agent design a question can reach 8 orchestrator calls plus 8 per sub-agent call, so "limit of 8" does not bound the cost of a question. ADR-0002 should say which one it means.
5. **The aircraft agent is a one-tool agent.** To keep the hand-off structured, the wrapper returns the `identificar_aeronave` result and discards the agent's prose. In practice it is a function with an extra model call. A deterministic step (or a tool the orchestrator calls directly) gives the same result at no model cost.
6. **The harness already found a tool-design bug.** `leer_directiva` returned an error without echoing the AD number, so the agent could not tell it had already read it and looped until the step limit. Tool outputs should echo their inputs. This is the "tool descriptions and error messages are part of the design" point in ADR-0002.
7. **17 questions cannot separate small differences.** One question is about 6 points. A claim like "multi-agent is X points better" needs several repetitions per variant (real models are not deterministic) and a confidence interval, or it is noise.

## Real model run

Not done. No free model is available in this environment without a new account or payment: no OpenRouter (or other) API key in the environment, and no local model server (Ollama or LM Studio) running. No account was created.

What a real run needs:

- An OpenRouter key on the free plan (Jose's decision), `langchain-openai`, and a `make_model` that returns a chat model pointed at OpenRouter. The harness already takes a model factory and records `usage_metadata` tokens, latency, model calls and tool calls.
- Quota. One pass of 17 questions ≈ 17 × 2.5 ≈ 43 requests for the baseline and ≈ 83 for multi, about **126 requests, 2.5 days of the 50/day free quota**, before retries. Three repetitions per variant ≈ 8 days. Buying credits raises the cap but is a purchase, so it is Jose's call.

## Verified vs unverified

**Verified** (by running code or reading the installed package, 2026-12-02):

- Installed versions: `langchain` 1.5.2, `langgraph` 1.2.25, `langchain-core` 1.8.5.
- `langgraph.prebuilt.create_react_agent` is deprecated since LangGraph 1.0 in favour of `langchain.agents.create_agent` (deprecation notice in the source).
- `ModelCallLimitMiddleware(run_limit=N, exit_behavior="error")` stops after exactly N model calls (test asserts 8) and raises `ModelCallLimitExceededError`, which the spike turns into the Spanish message.
- Callbacks passed to the orchestrator reach the sub-agents invoked inside its tools (data tool calls are counted equally in both variants).
- All results in the table above, and 8/8 tests passing.
- OpenRouter free models (`:free`): 50 requests/day and 20/minute without credits; failed requests also count. Source: [OpenRouter FAQ](https://openrouter.ai/docs/faq) and [pricing](https://openrouter.ai/pricing), via a web search on 2026-12-02.

**Unverified:**

- Any accuracy, token or latency figure for a real model. None was run.
- That real token cost scales like the prompt-character proxy (tool schemas are not counted).
- That a free model can meet the p95 < 20 s target with up to 10 sequential calls per question.
- LangGraph's `recursion_limit` counts graph steps (model and tool nodes), not model calls, so "recursion limit of 8" in plan Task 17 would allow only about 4 model calls. This comes from reading, not from a test here; the spike uses the middleware instead.
- The hours below are estimates.

## Cost of keeping the baseline in Phase 1

| Item | Estimate | Note |
|---|---|---|
| Single-agent baseline | 0 h extra | It is plan Task 17 already |
| Eval set and scorer in `evals/`, on real slice data | 3–4 h | This spike is the template; cases become hand-checked registrations from the private repo |
| One real comparison run | ~1 h of work, 3+ days of free quota | Needs the OpenRouter key; quota is the real constraint |
| Multi-agent version in Phase 1 as well | 5–8 h | Sub-agent wiring, structured hand-off with `response_format`, per-question budget, tests. The regulations agent has no data until Phase 2 |

## Recommendation for ADR-0002

Keep the single-agent baseline as the Phase 1 build, and keep the comparison harness, but move the multi-agent build and the real comparison to Phase 2, as ADR-0002 proposes.

- The baseline costs nothing extra: it is Task 17.
- The comparison only becomes informative with a real model, and the free quota makes one fair run a multi-day job. In Phase 1 that time is better spent on P1 and P3 correctness.
- Phase 1 has no regulations data, so a multi-agent version would compare three agents where one has nothing to do.
- The spike already gives two defensible, measured design facts for the portfolio: multi-agent doubles model calls on the same tools, and the aircraft step does not need to be an agent.

Suggested edits for Jose to consider (not made):

- State that the step limit is per question across all agents, or give a separate per-question budget.
- Replace "recursion limit of 8" in Task 17 with a model-call limit via `ModelCallLimitMiddleware`, and use `create_agent`, not the deprecated `create_react_agent`.
- Consider the aircraft step as a deterministic call rather than an agent.

ADR-0002 stays **Proposed**. Jose decides.
