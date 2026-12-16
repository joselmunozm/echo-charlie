# echo-charlie — System design

Status: draft for review · 2026-12-02 · Phase 1 scope

Every acronym and aviation term is explained in the [glossary](#glossary) at the end.

## 1. Goal

Given the registration of a Spanish aircraft, the copilot says **which airworthiness directives (ADs) may affect it** and explains in Spanish **what the maintenance regulations require**. Every claim cites its source and the date of the data.

- Users: private aircraft owners and flying-club technical managers in Spain.
- Questions it must answer:
    - P1: which ADs may affect my EC-XXX?
    - P2: what is new this month?
    - P3: what does AD N require, and since when?
    - P4: what do the regulations say about a maintenance obligation?
    - P5: counts and summaries.
- What it never does:
    - certify compliance;
    - claim an AD applies when applicability depends on serial number, part or modification;
    - name an operator;
    - treat an AD that EASA did not adopt as applicable.

This is a public portfolio project with public data and zero cost. The fixed reference for the goal is the [north-star page](https://claude.ai/artifact/GmZm2Mezyv4eSoEdBCxzwd).

**Phase 1** delivers P1 and P3 for the slice chosen in the architecture decision record [ADR-0003](adr/0003-initial-vertical-slice.md): Piper PA-28 and Cessna 150/152/172, 261 aircraft. Delivery is through MCP tools on a deployed service.

## 2. Non-functional requirements

These are Phase 1 targets. Phase 2 measures them with tracing and revises them.

| Requirement | Target | Basis |
|---|---|---|
| Latency, deterministic path (`/v1/aircraft/{reg}` + `/v1/directives`, warm) | p95 < 1 s | Indexed SQL plus code; no model call |
| Latency, agent answer (warm) | p95 < 20 s | Free OpenRouter models; streaming comes in Phase 2 |
| Cold start (Container App at zero, database auto-paused) | ≤ 60 s, documented | The price of zero cost; wake before demos |
| Cost per query | €0 | Free quotas only |
| Volume | ≤ 50 agent questions per day | OpenRouter free limit; the deterministic path is not limited |
| Data freshness | Registry ≤ 45 days, ADs ≤ 3 days; older data is flagged as stale in the answer | Sources publish monthly (registry) and daily (ADs) |
| Correctness, P1 | No missed AD and no non-adopted AD for 10–20 hand-checked registrations | MVP success criterion 2 |
| Catalog resolution | Precision and recall on 100 hand-labelled slice registrations, reported with a 95% interval | MVP success criterion 1 |
| Abstention | 100% on operator, compliance and serial-dependent applicability questions in the evaluation set | MVP success criterion 3 |
| Availability | Best effort, no SLA | Personal portfolio |

## 3. Architecture

Two layers. **Ingestion** runs in batch and is the only writer. **Query** only reads. No source website is queried while answering; the one exception is fetching an AD PDF that has not been ingested yet.

```
 Ingestion (GitHub Actions, batch)                    Query (Azure Container Apps)
 ─────────────────────────────────                    ────────────────────────────
 AESA registry PDF ─┐                                  MCP client / Streamlit
 EASA AD pages     ─┼─> parse · normalize · validate          │
 EASA TCDS PDFs    ─┘          │                              ▼
                               │                       FastAPI ── /v1/... (deterministic)
           raw → extracted (private repo)                 │    └─ /    (MCP tools, mounted last)
                               │                          │    └─ /v1/ask (single agent ─> OpenRouter)
                               ▼                          ▼
                        Azure SQL (free offer) <── Repository (read-only)
```

- **Where logic lives.** Domain logic is plain Python in `echo_core`: registration normalization, catalog resolution, applicability filtering. It imports nothing from `api`, `ui` or `ingest`.
- **Repository.** A `Repository` protocol has two implementations: a snapshot (tests, local) and Azure SQL (deployed). One contract test suite runs against both.
- **Agent.** Agents reach data only through typed tools ([ADR-0002](adr/0002-fixed-workflows-single-agent.md)): `identificar_aeronave`, `buscar_directivas`, `leer_directiva` and, for P5 only, `consulta_sql`. The aircraft step passes a structured model id to the directives step, never free text. SQL written by the model, used only for P5, passes a read-only guard (sqlglot, T-SQL, allowed tables only).
- **Deployment.** GitHub Actions deploys to Azure with OIDC federation, so no cloud credentials are stored. Infrastructure is code ([ADR-0004](adr/0004-iac-tool-and-state.md)).
    - Images live in GitHub Container Registry; Azure Container Registry is paid.
    - Secrets are GitHub secrets for ingestion and native Container Apps secrets for the API and UI; Key Vault charges per operation.
    - Region: not West Europe, which would not create SQL servers for the trial subscription. The first free database fixes the region for the rest, and the Container Apps go in the same region.
- **Observability.**
    - Langfuse traces only model and agent calls, instrumented with OpenTelemetry so the destination can change without code changes.
    - Application logs stay local during development. The Container Apps environment has no log destination, which avoids Log Analytics; logs are read live with `az containerapp logs show --follow`.
    - Application Insights comes once the system is stable.
    - Evaluation results that must last longer than Langfuse's 30-day retention are stored in the repo.

### When an agent, when a workflow

P1 and P3 are fixed workflows. Their answer is a function of the data, so they are code with unit tests. The agent adds value only in three places:

- understanding a free-text question;
- choosing which tool answers it;
- writing a cited explanation.

It never decides applicability. See [ADR-0002](adr/0002-fixed-workflows-single-agent.md).

The agreed design splits agents by question type: an orchestrator, an aircraft agent, a directives agent and a regulations agent. It is compared with a single agent using the same tools, and kept only if it wins on accuracy, latency or cost. ADR-0002 proposes building the single-agent baseline first (Phase 1) and the multi-agent version in Phase 2.

## 4. Data

| Source | Gives | Format | Phase 1 use |
|---|---|---|---|
| [AESA registry](https://www.seguridadaerea.gob.es/es/ambitos/aeronaves/registro-de-matriculas-de-aeronaves-civiles/registro-de-matriculas) | Registration, manufacturer, model, serial, engine, class | 317-page PDF, monthly | Yes |
| [EASA AD tool](https://ad.easa.europa.eu) | EASA ADs and foreign ADs with adoption status | One page per AD plus PDF; no API | Yes, slice models only |
| [EASA type certificate data sheets (TCDS)](https://www.easa.europa.eu/en/type-certificates) | Approved variants and engines | PDF per type | Yes, catalog seed |
| AESA national ADs | Ultralights, kit aircraft, Rotax | Web table plus PDF | Phase 2 |
| EUR-Lex, BOE | Maintenance regulations in Spanish | Document API | Phase 2 (P4) |

### Three data layers

Every source goes **raw → extracted → normalized**.
- Raw files are kept exactly as downloaded, in the private repo `echo-charlie-data`, with one manifest per sync (files, sizes, SHA-256 checksums).
- Extracted fields are kept next to them.
- Normalized data (matched against the model catalog) is loaded into Azure SQL.

Normalization can therefore be redone without downloading again.

### Registry facts (spike on the 1 Dec 2026 edition)

- **Size.** 5,589 active registrations. Classes: 1,970 `AVION`, 1,401 `ULM - AVION`, 1,042 `AFI - AVION` (amateur-built), 481 helicopters, 385 balloons, 138 gliders, 130 ultralight gyroplanes, and a small remainder.
- **Registration shapes.** Exactly two: `EC-AAA` (4,058) and `EC-AA9` (1,531, ultralights). Normalization therefore accepts `EC-` followed by two letters and one letter or digit, and nothing else.
- **Layout traps the parser must handle.**
    - Every cell has a drawn border, so `pdfplumber`'s table finder reads each row as its 10 cells (5,589 rows, all with a valid registration). Cells that wrap over several lines arrive whole, with `\n` at each break; a break can fall inside a word (`PLANEADOR/MOTOPL\nANEADOR`).
    - The serial column often reads `NO DISPONIBLE`.
    - Amateur-built rows with several builders repeat the class per line. Not seen with table extraction (no class cell contains `AFI` twice); probably an artifact of the spike's word grouping. To confirm in Task 8.
    - A footer block sits at the bottom of every page, outside the table.
- **Gaps.** 171 rows have no engine model. 22 rows have no class, and 5 have an ambiguous class.
- **Personal data.** In `AFI` rows the manufacturer column holds the names of private individuals, the builders. The ingest parser drops that field for `AFI` rows; names are never stored, indexed or shown.
    - Every amateur-built class starts with `AFI`: `AFI - AVION`, `AFI - AUTOGIRO`, `AFI - PENDULAR`, `AFI - HELICOPTERO (VTOL)`, `AFI - PLANEADOR/MOTOPL ANEADOR`, and one row with two classes.
    - The `Aircraft` model rejects a manufacturer on any class that starts with `AFI`, as a second barrier behind the parser.

### AD number facts (sample of the EASA tool, 9 Dec 2026)

A sample of 1,960 of the 17,509 publications listed in the EASA Safety Publications Tool, one list page in nine across all years:

- **EASA's own.** `2026-0232` (AD), `26-150` (PAD, proposed AD), `2026-0226-E` (emergency AD), `2013-0038-CN` (cancellation notice).
- **Other authorities** carry a country prefix: `US-2026-22-09`, `CF-2026-61` (Canada), `F-2005-175` (France), `G-2024-0003` (UK), `BR-2026-12-01` (Brazil), `RU-2019-322-02`, `ISR-I-32-25-01-7`, and others.
- **Revisions** are almost always a trailing `R` plus digits (`2026-0133R1`, `CF-2026-09R2`, `F-2001-547-083R1`). The Swedish authority writes `SE-1-142-R1`.
- **An "R" that is not a revision** is common: `BR-`, `RU-`, `ISR-`, and old UK numbers such as `G-2071-PRE80`.
- **Rare revision shapes.**
    - A revision of an emergency AD puts the `R` before the `-E`: `2007-0234R1-E` (1 in the sample). Its EASA page calls it "EAD 2007-0234R1-E", so its base is `2007-0234-E`.
    - The Swedish authority also used letter revisions: `SE-1-049-Rev-A`, `SE-1-016-Rev-B` (3 in the sample). `Rev-A` is read as revision 1, `Rev-B` as 2 (assumed from the letter order, not confirmed by EASA).
- **Only the latest version is listed.** The tool has no page for `2007-0234-E`, `SE-1-049` or `SE-1-142`, only for their revisions, and each revision page reads "Revision: Not applicable".

`split_ad_number` follows these facts. A revision is a trailing `R` plus digits, a Swedish `-Rev-` letter, or either of those before the `-E` emergency suffix. Anything else is part of the number, with revision 0.

Not covered yet, because their meaning is not verified: a trailing letter without `Rev` (`DCA-750XL-17A`, `SP-0012-2004-A`, 2 in the sample) and cancellation notices (`2013-0038-CN`, `2026-0001-E-CN`), which are kept whole as separate documents.

### Data model (Phase 1)

| Table | Key | Main columns |
|---|---|---|
| `aircraft` | `registration` | `manufacturer` (null for AFI), `model_raw`, `serial_number`, `engine_raw`, `aircraft_class`, `registry_edition` |
| `catalog_model` | `model_id` | `tcds_number`, `manufacturer`, `variant`, `product_type` (airframe, engine, propeller), `in_slice` |
| `catalog_alias` | (`alias_normalized`) | `model_id`, `method` (exact, rule, similarity, llm_proposal, manual), `confidence` |
| `directive` | (`ad_number`, `revision`) | `document_type` (AD, EAD, PAD, SIB, PSD, SD), `product_type`, `authority`, `original_authority`, `title`, `issue_date`, `effective_date`, `status`, `superseded_by`, `adopted_by_easa`, `tcds_number`, `applicability_depends_on_serial`, `source_url` |
| `directive_model` | (`ad_number`, `revision`, `model_id`) | — |
| view `directive_in_force` | (`ad_number`) | Latest revision only, already effective, status `active`, adopted (or national) |
| `sync_log` | (`source`, `synced_at`) | `rows`, `edition` |

- The schema is defined once, in SQLAlchemy Core (`echo_core/data/schema.py`). The DDL, the allowlist for the SQL guard and the schema description in the text2SQL prompt are all derived from it.
- There is no migration tool (Alembic): every table can be regenerated, so a schema change recreates and reloads the tables. Reloads go into new tables that are then swapped in, so the database is never empty.
- Catalog resolution runs as a cascade: exact → rules → similarity → model proposal → manual review. Each alias stores its method and confidence. Phase 1 implements exact, rules and manual.
- `data_as_of` in every answer comes from `sync_log`, never from the model.
- Adoption status is mandatory. A directive page whose status cannot be parsed fails ingestion; it never defaults.

## 5. Safety and governance

- **Abstain rather than guess.** If the aircraft cannot be resolved to a catalog model, the answer is "cannot determine", never an empty list. An empty list would read as "nothing applies".
- **Outside the slice means "not covered yet".** Ultralights, helicopters and the other models are in the registry before their directives are ingested. For them the answer says the aircraft is not covered yet. It never says that no directives apply.
- **Model-level matches carry a caveat.** When applicability depends on serial number, part or modification, the match is `match_basis="model"` and the agent repeats the caveat.
- **Personal data.** The registry has no owner or operator columns, but builder names in `AFI` rows are dropped at ingestion.
- **Data out of the public repo.** Raw PDFs, extracted CSVs and the snapshot live in a private repository. This reflects the EASA licence and the personal data above. The public repo and its images contain code only.
- **Licensing and scraping.** EASA offers no API. Whether automated download is allowed is an open question to EASA. Until it is answered, ingestion stays rate-limited, cached and limited to the slice models.
- **Untrusted text.** Directive text and PDFs are treated as untrusted input to the model. Phase 2 red-teams indirect prompt injection through these documents.

## 6. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Catalog cannot map old variants (C172 TCDS covers only 172R/S; 172N is the most common C172 in Spain) | Missed ADs on P1 | Hand-curated alias file in the private repo; resolution measured on 100 labelled registrations; unresolved means abstain |
| EASA forbids or blocks automated download | No AD ingestion | Slice-only, cached, rate-limited; question sent to EASA; manual export as fallback |
| Free-tier limits (OpenRouter 50 per day, Azure SQL 100k vCore-s per month) | Slow evals, paused database | Deterministic path needs no model; recorded responses in tests; database pauses rather than bills |
| Azure trial is disabled after 30 days (verified, [IaC spike](spikes/2026-12-iac.md)) | Deployed resources stop | Accepted by Jose (2026-12-02): the project is meant to finish within the trial; if not, recreate the environment in another subscription from IaC, whose state lives outside Azure ([ADR-0004](adr/0004-iac-tool-and-state.md)). No pay-as-you-go |
| Registry layout changes between editions | Ingestion breaks or silently drops rows | Every page's header row must match a strict layout template (titles and order), and every row must have one cell per column; any mismatch raises a specific error and the template is updated. The parser also asserts unique registrations and a row count within ±5% of the previous edition |

## 7. Decisions

| ADR | Decision | Status |
|---|---|---|
| [0001](adr/0001-data-store-azure-sql-free.md) | Azure SQL free offer as the single store | Accepted |
| [0002](adr/0002-fixed-workflows-single-agent.md) | Deterministic tools; agents split by question type; single-agent baseline built first | Accepted |
| [0003](adr/0003-initial-vertical-slice.md) | First slice: Piper PA-28 and Cessna 150/152/172 | Accepted |
| [0004](adr/0004-iac-tool-and-state.md) | OpenTofu with encrypted state in the private repo | Accepted |

Smaller decisions already fixed in the general plan are not repeated as ADRs:

- uv workspace;
- FastAPI with the MCP SDK v2 `MCPServer` mounted inside it;
- OpenRouter and Cohere on free plans;
- Langfuse for tracing;
- Pydantic at every boundary.

## 8. Open questions

- Does EASA provide a structured dump of ADs, and does it allow automated download? An email is pending.

## Glossary

### Aviation

| Term | Meaning |
|---|---|
| Airworthiness | An aircraft being fit to fly safely: approved design, maintenance up to date, mandatory corrections applied |
| AD (airworthiness directive) | Mandatory order from an aviation authority about a safety problem in a model: what is affected, what to do and by when. Variants: EAD (emergency AD); PAD (proposed AD, open for comments); SIB (safety information bulletin, not mandatory) |
| Adopted / non-adopted AD | EASA decides whether a foreign AD (e.g. from the FAA) applies in Europe. A non-adopted AD is not mandatory in Europe |
| AESA | *Agencia Estatal de Seguridad Aérea*, the Spanish aviation safety agency. It keeps the aircraft registry and publishes national ADs for aircraft outside EASA's scope |
| EASA | European Union Aviation Safety Agency |
| FAA | Federal Aviation Administration, the US aviation authority |
| TCDS (type certificate data sheet) | Document listing a model's approved variants, permitted engines and eligible serial numbers |
| Airframe | The aircraft without its engine: fuselage, wings and systems |
| Registration | The aircraft's identifier, painted on it. Spanish registrations start with EC ("Echo Charlie" in the aviation alphabet) |
| ULM | *Ultraligero motorizado*, powered ultralight. Very light aircraft with their own rules; their ADs come from AESA, not EASA |
| AFI | *Aeronave de fabricación por aficionados*, amateur-built aircraft |
| Slice | A small group of aircraft models built end to end before widening the coverage |
| Revision (of an AD) | A reissued version of a directive (suffix R1, R2…). Only the latest revision is in force |
| PSD, SD | Document types listed in the EASA tool next to AD, EAD, PAD and SIB. Meaning to be confirmed on the first ingested pages (not verified) |

### Engineering

| Term | Meaning |
|---|---|
| ADR (architecture decision record) | Short document recording one significant decision: context, decision, alternatives and consequences |
| NFR (non-functional requirement) | A requirement on how the system behaves (latency, cost, freshness), not on what it does |
| MVP (minimum viable product) | The smallest version that does the core job for the target user |
| p95 | 95th percentile: 95% of requests are at least this fast |
| SLA (service level agreement) | A formal availability promise. This project makes none |
| Agent | A language model that decides by itself which tools to call and in what order |
| Workflow | A fixed sequence of steps written in code |
| MCP (Model Context Protocol) | Standard protocol for exposing tools to language-model clients |
| Text2SQL | The model writes an SQL query from a question in natural language |
| T-SQL | The SQL dialect of SQL Server and Azure SQL |
| sqlglot | Python library that parses SQL; used to check that model-written SQL only reads |
| RAG (retrieval-augmented generation) | The model answers from documents retrieved for the question |
| Embedding / vector | A list of numbers representing a text, so that similar texts are close together |
| DiskANN | The approximate nearest-neighbour vector index available in Azure SQL |
| vCore-second | One second of one virtual CPU core; the unit of Azure SQL's free monthly quota |
| IaC (infrastructure as code) | Cloud resources defined in versioned files and created by a tool (Terraform, OpenTofu) |
| OIDC federation | Azure trusts identity tokens issued by GitHub Actions, so no cloud credentials are stored in GitHub |
| Microsoft Entra | Azure's identity service; the database accepts only Entra identities, no SQL passwords |
| CI/CD | Continuous integration (checks on every change) and continuous delivery (automatic deployment) |
| GHCR | GitHub Container Registry, where container images are stored |
