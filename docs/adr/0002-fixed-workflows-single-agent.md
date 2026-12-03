# ADR-0002: Deterministic tools, agents split by question type, and a single-agent baseline built first

- Status: Accepted (Jose, 2026-12-02): single-agent baseline first, because model usage must stay low on free quotas.
- Date: 2026-12-02
- Evidence: [agent baseline spike](../spikes/2026-12-agent-baseline.md)

## Context

An **agent** here is a language model that decides by itself which tools to call and in what order. A **workflow** is a fixed sequence of steps written in code.

The core question, "which airworthiness directives (ADs) may affect EC-XXX?", has a deterministic answer:

1. The registration gives a row in the AESA registry.
2. The raw model and engine names map to catalog model ids.
3. The model ids give the directives, filtered by adoption status.

An AD is a mandatory order from an aviation authority to fix a safety problem on a model. EASA can adopt a foreign AD, for example one from the US authority (FAA), or decide not to. A non-adopted AD is not mandatory in Europe.

The design agreed on 1 Dec 2026 is as follows.

- **Agents, split by question type:**
    - an orchestrator that understands the question, plans the steps and composes the cited, dated answer;
    - an aircraft agent: registration → normalized airframe and engine model ids;
    - a directives agent: model ids → applicable directives and their adoption status;
    - a regulations agent: maintenance obligations, cited by article and regulation.
- **Hand-off:** the aircraft step passes a **structured model id** to the directives step, never free text.
- **Tools:**
    - `identificar_aeronave(matricula)`
    - `buscar_directivas(modelos, motor, desde, autoridad)`
    - `consulta_sql(sql)`, read-only
    - `leer_directiva(numero, seccion)`
    - `buscar_normativa(texto)`
    - `calcular_plazo(fecha, dias)`
- **Rules:** counts, dates and deadlines are computed by the database or by code, never by the model. Every loop has a step limit and says so when it runs out.
- **Mandatory experiment:** the multi-agent version is compared with **a single agent that has the same tools**, on accuracy, latency and cost. Multi-agent is kept only if it wins on something measurable.

## Decision

1. Each tool's logic is plain Python in `core`, unit-tested without a model. The tools only expose that logic. Applicability is never decided by the model.
2. The single-agent baseline is built first, in Phase 1, Week 4. It has the same tools and a hard limit of 8 steps. The multi-agent version (orchestrator + three agents) follows in Phase 2, and the mandatory experiment compares the two.

## Why build the baseline first

- The experiment needs both versions. Building the simpler one first gives a working end-to-end result sooner.
- The tools, their descriptions and the abstention tests are shared, so nothing built for the baseline is thrown away.
- Phase 1 covers only P1 (which ADs may affect my aircraft) and P3 (what AD N requires). The regulations agent has nothing to do until the regulations source is ingested in Phase 2.

- **Model usage (measured in the spike, fake model).** On the same tools and questions, the multi-agent design makes about twice the model calls per question (4.9 vs 2.5; worst case 10 vs 5). With free quotas such as OpenRouter's 50 requests per day, the baseline is the cheaper default.

## Alternatives considered

- **Build the multi-agent version first,** as originally sequenced. The experiment would then lack a baseline until later, and Phase 1 would spend time on hand-offs between agents.
- **No agent, only a form and fixed endpoints.** This covers P1 and P3, but not free-text questions or regulation explanations, which are the point of a copilot.
- **The model writes SQL for everything (text2SQL).** The model would effectively compute applicability, which breaks the "model never computes" rule.

## Consequences

- The highest-risk behaviours are unit-tested in code, not in prompts:
    - never listing non-adopted ADs;
    - "cannot determine" instead of an empty list;
    - caveats when a match is by model only.
- Agent tests check tool routing, citation and abstention with a scripted fake model.
- Tool descriptions and error messages are part of the design (Week 4: context engineering).
