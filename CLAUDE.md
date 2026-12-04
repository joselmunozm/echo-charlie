# Echo Charlie — project rules

Echo Charlie is a copilot that, from a Spanish aircraft registration, lists the airworthiness directives that may affect it and explains the maintenance regulations in Spanish, always citing source and data date. It is a personal portfolio project inside Jose's Senior AI Engineer training plan.

- Fixed goal: https://claude.ai/artifact/GmZm2Mezyv4eSoEdBCxzwd
- General plan (Claude Docs): https://claude.ai/artifact/QUjS6qsPc6Ts3HyVKjfNfH
- Design and decisions: `docs/design.md`, `docs/adr/`. Current phase plan: `docs/superpowers/plans/`.

## Working with Jose

- Talk to Jose in **Spanish**. Write all code, documentation, commit messages, names and PR text in **English**.
- Never use an acronym or aviation term without explaining it on first use. Docs link to the glossary in `docs/design.md`.
- Always separate **verified** facts from **unverified** ones. Do not state limits, prices or API behaviour from memory as fact.
- Decisions are Jose's. New ADRs start as **Proposed**; only Jose accepts them. If he corrects you, re-check instead of defending.
- Jose writes the deterministic code himself, test first (TDD): parsers, normalization, catalog, use cases, SQL guard. Claude pairs and reviews those; it may implement scaffolding, infrastructure, CI/CD, MCP wiring and agents. Do not hide complexity.
- Build in vertical slices: one small group of aircraft end to end, measured, then widened.

## Hard constraints

- **Zero cost.** Azure only on free offers; otherwise a free alternative. No purchase or paid service without Jose deciding it first.
- **Data never in the public repo.** PDFs, extracted data, snapshots, hand labels and caches live in the private repo `echo-charlie-data`, checked out at `../echo-charlie-data` from the main checkout (`~/Documents/echo-charlie/echo-charlie-data`). Layout: `raw/`, `extracted/`, `snapshot/`, `cache/embeddings/`, `manifests/` (one JSON per sync, with checksums).
- **Personal data.** In the AESA registry, the manufacturer column of amateur-built aircraft (`AFI` classes) holds private individuals' names. Drop it at parse time; never store, load, log or show it.
- **No AERO or client data, code or prompts** anywhere, including notes.

## Product rules (tested in code, not just prompted)

- The model never computes: counts, dates and deadlines come from SQL or code.
- Every answer cites the source of each claim and the date of the last data sync (`data_as_of`).
- Abstain rather than guess:
    - unresolved aircraft → "cannot determine";
    - aircraft outside the ingested slice → "not covered yet";
    - never an empty directive list that reads as "nothing applies".
- Never list a directive EASA did not adopt. Serial-, part- or modification-dependent applicability is a model-level match with a caveat.
- Never certify compliance or say who operates an aircraft.
- Every agent loop has a step limit and says so when it hits it.
- Agents reach data only through typed tools (`identificar_aeronave`, `buscar_directivas`, `leer_directiva`, `consulta_sql`, `buscar_normativa`, `calcular_plazo`). The aircraft step passes a structured model id, never free text. Only model-written SQL (`consulta_sql`) goes through the read-only sqlglot guard, which fails closed.
- No source website is queried while answering; ingestion is batch only. The only exception is fetching a not-yet-ingested AD PDF.

## Git workflow

- Work only on `feature/<topic>` branches, in both repos. Never commit to `main`; changes reach `main` through a pull request.
- Claude pushes feature branches when asked, but never opens, edits or merges pull requests: Jose does that.
- pre-commit hooks are the safety net in both repos and enforce:
    - commits only on `feature/*`;
    - no secrets (gitleaks, private keys);
    - no files over 500 KB in the public repo, 20 MB in the data repo;
    - no data files in the public repo;
    - valid YAML/TOML/JSON;
    - ruff on Python files.
- Never bypass the hooks (`--no-verify`, `SKIP=…`). If a hook is wrong, fix its configuration in its own commit. CI runs the same hooks.
- **Third-party actions are pinned to a full commit SHA**, with the release tag in a comment. Dependabot (`.github/dependabot.yml`) proposes the new SHAs. A tag or `@main` can change under us without review.
- One-time setup per machine and clone:
    - `uv tool install pre-commit`;
    - `pre-commit install --allow-missing-config` in this repo. The flag is needed because the hook lives in the `.git` shared by the main checkout and every worktree, and a checkout without `.pre-commit-config.yaml` must not be blocked;
    - `pre-commit install` in `echo-charlie-data`;
    - keep the virtual environment out of `~/Documents`, which iCloud syncs: iCloud marks files in it hidden, and Python 3.13 skips hidden `.pth` files, which breaks the workspace imports. In each checkout or worktree, run `ln -s ~/.venvs/echo-charlie/<checkout-name> .venv` before `uv sync --all-packages`.
- Update hook versions with `pre-commit autoupdate`, on a feature branch.
- In `echo-charlie-data` the fixers never touch `raw/`, `extracted/`, `snapshot/` or `cache/`. Data files must stay byte-for-byte as their manifests record.

## Engineering rules

- Layout: uv workspace `packages/{core,api,ui,ingest}`. `core` imports nothing from `api`, `ui` or `ingest` (import-linter). Tests in `tests/{unit,llm_behavior,sql,integration,e2e}`, evals in `evals/`.
- The schema is defined once, in SQLAlchemy Core (`echo_core/data/schema.py`). No Alembic: tables are recreated and reloaded into new tables that are then swapped in.
- Pydantic at every boundary, with frozen domain models.
- Automated tests never call a real model (fake model or recorded responses) and CI never touches the real database. E2E with the real model is manual only (`e2e.yml`).
- Quality gates: ruff, mypy (strict in `core`), pytest, import-linter, pre-commit.
- **Libraries change faster than memory.** Before using an API or a config option:
    - read the docs for the version pinned in `uv.lock` (Context7 with that version, or the installed source);
    - try any new tool configuration in a throwaway directory before applying it to the repo, then check that each gate fails when it should.
- **Refactors keep behaviour.** A refactor:
    - keeps runtime behaviour and the public API;
    - stays inside the modules it was asked to touch;
    - changes no test, except to rename or move it;
    - is committed apart from any change in behaviour.

  Run the formatter, mypy and the tests after each step.

## Code style

ruff enforces these rules; the config lives in the root `pyproject.toml`.

- **PEP 8.** Lines up to 99 characters (PEP 8's limit for team-maintained code); comments and docstrings wrap at 72. Naming follows PEP 8 (pep8-naming).
- **PEP 257 docstrings** on public modules, classes and functions (pydocstyle, `pep257` convention). Tests are exempt.
- **Packages:**
    - every package has an `__init__.py`, so there are no implicit namespace packages;
    - no `__init__.py` is empty: it starts with a docstring saying what the package holds;
    - the `echo_core` subpackages from the plan's file structure exist from the start, each `__init__.py` with its docstring; never delete package structure without asking Jose.
- `py.typed` (the PEP 561 marker) is the only file that is empty on purpose.
- Test folders are not packages: no `__init__.py` under `tests/`.
- **Regular expressions without runaway backtracking (ReDoS).** Neither ruff nor CI checks this, so it is a review point. The parsers read long PDF text, where a bad pattern can take super-linear time.
    - Prefer `str` methods when they are enough: `split`, `partition`, `rpartition`, `startswith`, `endswith`, `in`.
    - Never combine overlapping or nested quantifiers (`(a+)+`, `(\s*\w*)*`, `.*.*`, `\S+\S*`).
    - Avoid an unbounded quantifier followed by `$` or `\Z` on long text.
    - When a regex is needed:
        - anchor it at the start;
        - give each quantifier a disjoint character class;
        - add a test that runs it on a long input (for example 300,000 characters) within a time limit.
