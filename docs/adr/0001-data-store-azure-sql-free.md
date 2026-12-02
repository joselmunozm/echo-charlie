# ADR-0001: One store for relational data and vectors — Azure SQL Database free offer

- Status: Accepted
- Date: 2026-12-02

Terms are explained in the [glossary](../design.md#glossary).

## Context

The copilot needs:

- relational data: registry, model catalog, directives with adoption status and supersession;
- exact SQL for counts and dates, because the model never computes them;
- later, vector search over the regulations.

It must cost €0 indefinitely, stay reachable from Azure Container Apps, and keep data out of the public repo and its images.

## Decision

Use **Azure SQL Database on the free offer** as the single store, with Microsoft Entra-only authentication (Azure identities, no SQL passwords). It is configured to auto-pause and to pause, rather than bill, when the monthly free limit is reached. Vectors use the native `VECTOR` type with a DiskANN index, the approximate nearest-neighbour index that Azure SQL offers.

## Alternatives considered

| Option | Why not |
|---|---|
| Azure Database for PostgreSQL + pgvector (PostgreSQL's vector extension) | Free only for the first 12 months of an Azure free account; after that it is billed |
| Azure AI Search, free tier | Vectors only; relational data and counts would need a second store. Tiny free quota |
| SQLite file shipped in the container image | Data would sit inside the image published from a public repo, which breaks the data-out-of-public-code rule |
| Hosted vector database, free tier + another relational store | Two stores and two sets of credentials for a small dataset |

## Evidence

Checked earlier and recorded in the general plan:

- A DiskANN index works on the free offer, and `WITH APPROXIMATE` search was tested on the real database.
- sqlglot parses the T-SQL the guard needs, except `VECTOR_SEARCH`. Vector queries are therefore built by code, never by the model.

## Consequences

- **Cold start.** The database auto-pauses after about 15 minutes idle and the first query wakes it, so the design accepts and documents a cold start of up to about 60 s. Wake it before demos.
- **Vector reloads.** The DiskANN index needs an integer primary key and at least 100 rows, and it forbids `TRUNCATE`. Vector tables are therefore reloaded into new tables and swapped (Phase 2). Phase 1 has no vector tables.
- **Repository protocol.** A snapshot implementation keeps tests and local work independent of Azure. One contract test suite runs against both implementations.
- **Capacity.** Monthly free capacity is 100,000 vCore-seconds (seconds of one virtual CPU core) and 32 GB. Scheduled ingestion must stay well inside that.
