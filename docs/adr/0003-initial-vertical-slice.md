# ADR-0003: Initial vertical slice — Piper PA-28 and Cessna 150/152/172

- Status: Accepted (Jose, 2026-12-02)
- Date: 2026-12-02

Terms are explained in the [glossary](../design.md#glossary).

## Context

The minimum viable product (MVP) advances in vertical slices: one small group of aircraft end to end, measured, then widened. The first slice decides what the model catalog, the ingestion of airworthiness directives (ADs) and the evaluation set must handle first.

The numbers below come from the registry of the Spanish aviation authority (AESA) of active registrations as of 1 Dec 2026: 5,589 aircraft, 317 pages.

| Candidate | Aircraft | Raw model strings | Directives come from |
|---|---|---|---|
| Piper PA-28 (all) + Cessna 150/152/172 | 261 | 29 | European authority (EASA), mostly ADs from the US authority (FAA) that EASA adopted (US designs) |
| Tecnam P2008/P2002 | 99 | 2 | EASA (European design) |
| Ultralights (`ULM - *` classes; ULM = *ultraligero motorizado*, powered ultralight) | 1,531 | 193, 53 rows with no model | AESA national ADs |

Registry facts that affect any slice:

- Registrations have exactly two shapes: `EC-AAA` (4,058 rows) and `EC-AA9` (1,531 rows, ultralights).
- 171 rows have no engine model.
- For amateur-built aircraft (`AFI - *` classes; AFI = *aeronave de fabricación por aficionados*), the manufacturer column holds the names of private individuals (the builders).

## Decision

Start with **Piper PA-28 (all variants) and Cessna 150/152/172**, using the engines the registry lists for them (Lycoming and Continental).

## Rationale

- **It exercises the riskiest path first.** These are US designs, so most of their directives are FAA ADs that EASA adopted, or chose not to adopt. Listing a non-adopted directive as applicable is the most serious error the product can make.
- **It hits the known catalog gap early.** The C172 type certificate data sheet (TCDS: the document that lists a model's approved variants, engines and eligible serial numbers) only covers the 172R and 172S, but the most common variant in Spain is the 172N (25 aircraft). Old models need another catalog source, and this slice forces that design now.
- **It is the right size.** 29 raw model strings can be labelled by hand in a day, and 261 aircraft give a meaningful evaluation set.
- **It matches the target user.** Flying-club and private owners fly these aircraft.

## Alternatives considered

- **Tecnam P2008/P2002.** The catalog is nearly trivial (2 strings), but it never touches FAA adoption or old models. It would make the first measurement look better than reality. It is a good second slice for the Rotax 912 engine path.
- **Ultralights.** This is the largest group, but it has 193 inconsistent model strings, 53 rows without a model, and directives from a different authority (AESA). Too much catalog work before the first end-to-end result. It goes in Phase 2.

## Consequences

- The evaluation set comes from these 261 aircraft: 100 hand-labelled registrations in Phase 1.
- Ingestion only fetches EASA directive pages for these models and engines. This keeps scraping small while the question to EASA about automated download is open.
- The AESA national-directive pipeline is not built in Phase 1.
- Builder names never leave ingestion. The `AFI` manufacturer field is dropped at parse time, even though `AFI` is outside this slice.
