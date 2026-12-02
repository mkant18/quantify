# Lane 5: Data store and graph model
Researched: 2026-12-01. All "accessed" dates are 2026-12-01. Builds on `docs/research/05-graph-model-and-stats.md` (cited as R05). About 17 searches and fetches used. Many findings are from search summaries, not full pages; those are marked.

## 1. Scope
This layer stores what Quantify knows: contracts, clause instances, patterns, disputes, the "triggered-by" links with their evidence grade (T1, T2, T3), outcomes, and where every fact came from. It also has to store who may see what (the permission system), keep derived statistics reproducible, and support looking up similar clauses. A "graph" here means data stored as things (nodes) and connections between them (edges). A "native graph database" is a product built around that shape. The question for a law student: at demo scale (thousands of contracts) and pooled-firm scale, do we need one, or does an ordinary database do the job?

Size estimate [inference]: thousands of contracts times roughly 30 to 60 clauses each is about 100,000 to a few hundred thousand clause rows for the demo. Pooled across many firms, perhaps single-digit millions of rows. Both are small by database standards. Queries are shallow (dispute, link, clause, pattern, other disputes: 2 to 4 hops).

## 2. Option table

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| 1 | PostgreSQL, plain relational (edge tables, recursive queries, JSONB) | Mainstream | Very high | Free self-hosted; managed about tens of dollars a month [unsourced] / same, scaled | PostgreSQL Licence (permissive) [unsourced] | Strong: row-level security (RLS) built in, runs in a firm's own tenancy, swappable, boring | Deep recursive traversals slow; not needed here | Primary (RLS docs); secondary (traversal benchmarks) |
| 2 | Postgres + pgvector (vectors in the same database) | Mainstream | High (v0.8.7) | Free / free | Licence not shown on page read [unverified]; widely reported as permissive | Strong: one store for clauses, vectors, permissions | Approximate indexes filter after the search, so RLS plus vector search can return too few rows; tenant isolation needs partitioning | Primary (README) |
| 3 | Postgres + Apache AGE (openCypher inside Postgres) | Semi-mainstream | Medium (v1.8.0; supports PG 11 to 18) | Free / free | Apache-2.0 | Good: Cypher queries plus Postgres security; RLS support added in 1.7.0 (secondary) | Smaller community; RLS behaviour on graph label tables (which inherit from base tables) needs testing; managed-cloud availability varies [unsourced] | Primary (repo); secondary (RLS) |
| 4 | Neo4j Community | Mainstream (graph) | Very high | Free / free | GPLv3 | Weak for permissions: Enterprise-only role-based, property-based and sub-graph access control, online backup, clustering | GPLv3 obligations if shipped to a firm; no built-in per-record visibility | Primary (operations manual, licensing page); secondary (limits detail) |
| 5 | Neo4j Enterprise / Aura | Mainstream | Very high | Commercial; price not found [unverified] / commercial | Neo4j Software Agreement | Good: has the access controls; R05 notes a free Startup License for 50 or fewer employees (unverified here) | Cost, vendor lock-in, firm-tenancy deployment terms | Primary (licensing page, partial) |
| 6 | Memgraph | Niche | Medium-high | Community free; Enterprise reported from about USD 25,000 a year (16 GB) / same | Community: Business Source License (source-available, not open source); Enterprise: commercial | Weak: RBAC, multi-tenancy and audit logs are Enterprise-only | Licence cost, BSL restrictions | Secondary (search summary of Memgraph pages) |
| 7 | Embedded graph: Kuzu and forks (LadybugDB, RyuGraph) | Exotic | Low-medium | Free / free | MIT (Kuzu and LadybugDB per R05; fork licences not re-verified) | Neutral: embedded, runs anywhere, but no permission model | Kuzu archived Oct 2025 (acquired by Apple); LadybugDB reported at v0.19.1 in Aug 2026, but sources are blogs; single-maintainer-style risk | Secondary |
| 8 | FalkorDB | Niche | Medium | Free / unknown | SSPLv1 (not OSI-approved; restricts offering as a service) | Weak: SSPL is awkward for a product delivered to firms; multi-tenancy is a vendor claim | Licence | Primary (vendor docs), vendor claims |
| 9 | RDF / triple stores (Oxigraph, Apache Jena Fuseki, GraphDB) | Mainstream in academia, exotic in legal tech | High | Free / free | Oxigraph: Apache-2.0 or MIT; Jena [unverified] | Poor fit: attaching evidence grade to a link needs RDF-star or reification; no row-level security; R05 already chose property graph | Awkward modelling for edge properties; permissions bolted on | Secondary (Oxigraph README); R05 for the property-graph argument |
| 10 | TypeDB | Exotic | Medium (3.0 Rust rewrite) | Free community / unknown | Reported MPL-2.0 (secondary); production may need paid edition [unverified] | Neutral: strong typed schema, small community | Learning curve; unknown permissions story | Secondary |
| 11 | Dgraph | Niche | Medium | Free / unknown | Reported Apache-2.0 for core, source-available licence for enterprise features; 2026 status unconfirmed | Neutral | Vendor and licence uncertainty | Secondary |
| 12 | Document store (MongoDB, or Postgres JSONB used as one) | Mainstream | Very high | Free-managed / modest | MongoDB: SSPL; Postgres JSONB: permissive | Poor as the core (relationships are the point); fine for storing raw extracted JSON | Joins and referential integrity are weak in a document store | [unsourced] |
| 13 | Columnar analytics: DuckDB + Parquet files | Mainstream (analytics) | High | Free / free | MIT [unsourced] | Good as a side-store for statistics and batch exports; not for multi-user permissions | Not a transactional multi-user server; DuckPGQ graph extension is experimental, and per its docs is not available for DuckDB 1.5.x | Primary (DuckDB docs, search summary) |
| 14 | Dedicated vector store (Qdrant) | Mainstream (vector) | High | Free self-hosted / modest | Apache-2.0 | Neutral: payload filters and tenant partitioning exist; adds a second system whose permissions must match Postgres | Permission drift between two stores | Primary (Qdrant docs) |
| 15 | Hybrid: Postgres as system of record, optional graph or vector index rebuilt from it | Mainstream pattern | High | Free / modest | Mixed | Strong: permissions live in one place; the graph is disposable | Two things to keep in sync (only if a graph database is added) | [inference] |

## 3. Notes per option

**1. Plain Postgres.** Edge tables (one row per connection) and recursive queries ("walk the links") handle shallow traversals easily. One self-run benchmark reported a 6-hop recursive query in about 0.16 ms on a low-millions-row database. A vendor of a graph add-on reported that deep traversals on a 335,000-node tree took 47 seconds with a recursive query against 227 ms in its tool. Treat both as indicative, not independent. The risk is cycles and deep paths, which Quantify's 2 to 4 hop questions do not hit [inference]. Sources: https://dev.to/ineron/your-postgresql-already-has-a-graph-engine-you-just-have-to-build-it-2ng7 ; https://pgxn.org/dist/pg_igraph/ . Postgres 19's built-in graph syntax (SQL/PGQ, standard property-graph queries) was reverted before release in September 2026 and will not ship before Postgres 20, expected September 2027 (secondary). Do not plan around it: https://neon.com/postgresql/postgresql-19/sql-pgq-graph-queries .

**Row-level security (RLS).** RLS is the database refusing to show a user rows that a policy forbids. In Postgres it is deny-by-default once switched on; policies can differ for reading and writing; restrictive policies combine with AND. Caveats from the official page: superusers and table owners bypass it unless `FORCE ROW LEVEL SECURITY` is set; foreign-key and uniqueness checks bypass it; policies that look at other tables cost more and can leak under concurrent updates; the simplest, fastest policy reads only the row's own columns. Source: https://www.postgresql.org/docs/current/ddl-rowsecurity.html . Design consequence [inference]: stamp each row with its own owner-firm and visibility columns so the policy needs no lookup.

**2. pgvector.** HNSW (graph-based) and IVFFlat (bucket-based) indexes. For filtered queries, approximate indexes filter after the index scan so results can fall short; it offers iterative scans as a fix; for tenant isolation it recommends partitioning or separate tables because a shared approximate index lets one tenant's vectors affect another's recall. Source: https://github.com/pgvector/pgvector . At this scale an exact (non-indexed) search over one clause type is likely fast enough [inference], which sidesteps the issue.

**3. Apache AGE.** Apache-2.0, v1.8.0, supports PostgreSQL 11 to 18, openCypher queries; page says nothing about RLS. Release 1.7.0 notes list "Add RLS support and fix permission checks", and its test file shows label tables inherit from base tables, so a policy on one may not cover the other. Sources: https://github.com/apache/age ; https://apache.googlesource.com/age/+/HEAD/regress/sql/security.sql (secondary reading of tests). Verdict: it gives the Cypher feel at no licence cost, but adds a moving part for a permission-critical store.

**4 and 5. Neo4j.** Community is GPLv3 and is described on Neo4j's page as intended for internal, non-production use; Enterprise falls under the Neo4j Software Agreement (https://neo4j.com/licensing/). The operations manual lists these rows as differentiating the editions: multiple databases beyond the default, role-based access control, property-based and sub-graph access control, autonomous clustering, online backup; its prose says Enterprise adds clustering, online backup and role-based access control, but the table's tick marks did not load, so Community's exact gaps on multiple databases and property-based control are not confirmed here (https://neo4j.com/docs/operations-manual/current/introduction/). A forum thread and the 4.0 manual (older, secondary) say Community has one user database and no role management. Takeaway: Community has no per-record visibility, so the app (or a separate layer) must enforce it. R05's lean toward Neo4j Community for the demo stands for modelling convenience, but it is weakest for the target architecture.

**6. Memgraph.** Community under BSL (source-available), Enterprise under a commercial licence; RBAC, audit logs, LDAP and multi-tenancy are Enterprise-only; reported price from USD 25,000 a year. Sources: https://memgraph.com/legal ; https://memgraph.com/enterprise (search summaries; I did not read the pages).

**7. Kuzu and forks.** Kuzu was archived 10 October 2025 after acquisition by Apple (R05, two sources). LadybugDB is described as the most established fork, with v0.19.1 reported in August 2026 and package renames (Python `ladybug`). RyuGraph is another fork. Sources are blogs and a community directory: https://oneuptime.com/blog/post/2026-08-12-kuzu-archived-pin-0-11-3-fork-or-migrate/view ; https://dbdb.io/db/ladybugdb . Official repository status was not read [unverified].

**8. FalkorDB.** Core under SSPLv1; its FAQ says some libraries and SDKs are more permissive and that multi-tenancy is in all plans (vendor claim). Whether the embedded variant has the same licence was not found. Source: https://docs.falkordb.com/references/license .

**9. RDF stores.** RDF stores facts as subject-predicate-object triples. R05 notes plain RDF cannot attach properties to a link without RDF-star (https://neo4j.com/blog/rdf-vs-property-graphs-knowledge-graphs/, vendor-biased). Oxigraph is Apache-2.0 or MIT (https://github.com/oxigraph/oxigraph). Its RDF-star support and Jena's licence were not confirmed. Not recommended given Quantify's core object is a link with a grade.

**10 and 11. TypeDB, Dgraph.** TypeDB 3.0 is a Rust rewrite and the project said it moved to a more liberal licence (reported MPL-2.0): https://typedb.com/blog/typedb-3-0-is-now-live . Dgraph reversed a Commons Clause and now ships enterprise features under a source-available community licence; 2026 position unconfirmed: https://blog.dgraph.io/post/relicensing-dgraph/ . Neither has evidence of a permission model suited to this task.

**12. Document stores.** Useful for holding raw model output as JSON (Postgres JSONB does this without a second system). Not a primary store: the product is relationships and joins [inference].

**13. DuckDB and Parquet.** Parquet is a compressed column file format; DuckDB queries it in-process. Good for the Python/Stan statistics layer (R05 keeps statistics outside the graph) and for exporting reproducible snapshots. The DuckPGQ graph extension is a community research project labelled incomplete, and its docs say it is not available in DuckDB 1.5.x: https://duckdb.org/community_extensions/extensions/duckpgq . Not for permissioned multi-user serving.

**14. Qdrant.** Apache-2.0; payload filters and tenant partitioning by a tenant-keyed payload index in a single collection: https://qdrant.tech/documentation/manage-data/multitenancy/ . Only worth adding if pgvector proves too slow, which is unlikely at this size [inference].

**15. Hybrid.** Postgres is the record. If a demo wants a graph visualisation or Cypher showcase, load a copy into a graph tool and treat it as disposable. [inference]

## 4. How provenance, evidence grades and visibility are stored [inference, building on R05]
- **Provenance.** One `source` table (kind, URL or firm file, retrieval date, licence, reliability). Every contract, dispute, outcome and attribution row carries `source_id`. Store a text hash and character span, not necessarily full text, so anonymisation can strip text later (R05 finding).
- **Evidence grade.** A column `grade` with a check constraint limited to T1, T2, T3 on the attribution row (the "triggered-by" link), plus `proposed_by` (model name and version), `confirmed_by` (lawyer), `confirmed_at`, and `audit_sample` boolean with a second reviewer's label in a child table. Headline counts are a view filtered to T1, so the rule "headline counts use T1 only" is enforced in one place, not in application code.
- **Side-awareness.** `dispute_party` rows (party, role, lost boolean) make each party's role and the losing side queryable.
- **Visibility.** Each row carries `owner_firm_id` and `visibility` (private, pooled-identified, pooled-anonymised-only). RLS policy on the owner column serves full detail; a separate view serves the anonymised form and returns rows only for groups at or above the minimum group size. A view that enforces a minimum group size is a plain SQL `HAVING count(*) >= k`. The anonymisation step is a pluggable ingestion function, as the settled constraints require.
- **Derived statistics.** Separate table keyed by (pattern version, stratum, model run), never overwritten, as R05 proposes.
- **Versioning.** Pattern id plus version; instance-to-pattern link carries a similarity score and is append-only.

## 5. Assessment of the schema fixes proposed in R05
Assessed against the settled constraints; all are R05 recommendations, not sourced facts.
1. **Source node, provenance on everything.** Adopt as is. Matches the pitch.
2. **Attribution as its own record (role, judged_by, evidence span, confidence, "none" option, multiple competing attributions).** Adopt, and add the settled fields: `grade` T1/T2/T3, proposed-by-model, confirmed-by-lawyer. R05's `judged_by` (court, lawyer, model) overlaps with the grade; keep both, since the grade is about the source of the finding and `judged_by` about who made the link [inference].
3. **Exposure window and dispute-history-known flag on Contract.** Adopt for the data model. Under the settled constraints the demo shows no rates, so the denominator fields matter for the later pooled version and for the over-representation statistic [inference]; keep them nullable for demo data.
4. **Dispute-to-contract many-to-many; contract related-to edge.** Adopt; this is a join table in Postgres.
5. **Merge Resolution and Damages into Outcome with an amount-status field.** Adopt, but because the demo shows no dollar amounts, amount fields can stay empty without breaking anything. Legal costs as a separate basis value: adopt.
6. **Deal context as attributes, not a node.** Adopt. Fits "deal context" as columns; matches a relational design.
7. **ClauseInstance stores text hash and span.** Adopt. Add the lawyer-readable features (efforts standard, cap basis, carve-outs) as a JSONB column plus a taxonomy label, per the settled wording unit.
8. **Pattern versioning with similarity score on the instance-of link.** Adopt. Under the settled constraints a "pattern" is a clause type plus features, so the pattern id may simply be a canonical combination of taxonomy label and feature values, and clustering becomes optional [inference].
9. **Derived layer separate from raw data.** Adopt.
10. **Add (not in R05).** Visibility and owner columns on every table; party role and losing side; governing law as a covariate column; a pooling-ready `anonymisation_run_id`; counterparty and post-signing events tables.
11. **R05's database pick (Neo4j Community).** Superseded for permissions reasons below.

## 6. Conflicts with settled constraints
- **Permission system versus Neo4j Community and Memgraph Community.** The access controls that would enforce full-versus-anonymised views are Enterprise-only in both. Either pay, or enforce visibility in application code (fragile) [inference].
- **Production runs in the firm's own tenancy versus restrictive licences.** GPLv3 (Neo4j Community), BSL (Memgraph) and SSPLv1 (FalkorDB) each add terms when software is delivered into a customer's environment; Neo4j's page says Community is for internal, non-production use. Postgres, AGE, Qdrant and Oxigraph carry permissive licences. Exact legal effect not analysed; a lawyer should read each licence [inference].
- **Two-to-three-month, non-engineer build versus a second database.** Each added system is another thing to run, secure and keep in sync with the permission model. Favours one store.
- **Pooled statistics versus Postgres RLS.** RLS gives deny-by-default per firm, but a pooled query must read across firms, so the pooled path should go through the anonymised view or a security-definer function, not through a role that bypasses RLS. Policies that look at other tables are slower and can leak under concurrent updates (official docs).
- **Swiss slice, multilingual text.** Not a storage problem for Postgres (full Unicode), but embedding models and full-text search configurations differ per language; this belongs to the models lane.
- **Kuzu-family options versus "cheap and boring".** Archived original and fast-moving forks are the opposite of boring.

## 7. Leaning (not a recommendation)
- **System of record:** Postgres, plain relational tables. Reason: matches scale, gives built-in row-level security, runs in a firm's tenancy, permissive licence, one system for a part-time builder.
- **Graph queries:** plain SQL joins and a recursive query for the 2 to 4 hop questions. Reason: no evidence deeper traversals are needed. Keep Apache AGE as a trial item only if Cypher is wanted.
- **Native graph database:** not needed at demo scale (thousands of contracts) or at pooled scale of single-digit millions of rows [inference]. Revisit only if path queries over many hops become the product.
- **Vectors:** pgvector in the same Postgres, exact search within a clause type first. Reason: avoids a second permissioned store.
- **Statistics layer:** DuckDB over Parquet exports, with Python or Stan, outside the transactional store (as R05 recommends).
- **Provenance, grade, visibility:** columns and constraints as in section 4, with the T1-only headline as a database view.
- **RDF and document stores:** not as primary stores.
- **If a graph database is wanted anyway:** a disposable copy, not the permissioned source of truth.

## 8. Unverified and open facts (ranked)
1. Real clause-and-link counts of the Swiss and US demo slices. Would confirm or overturn "no graph database needed".
2. Whether Neo4j Community today lacks multiple databases and property-based access control (the tick marks did not load), and Neo4j Startup License terms. Would settle whether Neo4j is a viable low-cost permission store.
3. AGE's RLS behaviour on label tables in a released build. Would decide whether AGE is safe for permissioned data.
4. Firm-tenancy hosting norms: whether firms require a particular managed database (for example, a cloud's managed Postgres supporting AGE or pgvector). Would change cost and which extensions are available. [unsourced]
5. LadybugDB's official licence, release cadence and bus factor. Would decide whether a free embedded graph is an acceptable fallback.
6. Licence terms of GPLv3, BSL and SSPL when delivered into a firm's tenancy, read by a lawyer. Would settle the licensing conflict above.
7. Independent benchmark of recursive queries on a graph the size of Quantify's. Cheap to run later.
8. Licence file of pgvector; Jena's licence and RDF-star support in Oxigraph. Minor.
9. Memgraph and Neo4j Enterprise prices for a pilot. Would size the paid-graph-database alternative.

## 9. Sources (all accessed 2026-12-01)
- `docs/research/05-graph-model-and-stats.md` (local)
- https://neo4j.com/licensing/ , Neo4j Licensing
- https://neo4j.com/docs/operations-manual/current/introduction/ , Neo4j Operations Manual introduction (feature table, ticks not readable)
- https://community.neo4j.com/t/neo4j-community-edition-limitations-deep-dive/71005 , forum thread (body not readable)
- https://neo4j.com/blog/rdf-vs-property-graphs-knowledge-graphs/ , RDF vs property graphs (vendor)
- https://memgraph.com/legal , Memgraph Legal Policies (via search summary)
- https://memgraph.com/enterprise , Memgraph Enterprise (via search summary)
- https://github.com/apache/age , Apache AGE repository
- https://apache.googlesource.com/age/+/HEAD/regress/sql/security.sql , AGE security tests
- https://dbdb.io/db/ladybugdb , LadybugDB entry
- https://oneuptime.com/blog/post/2026-08-12-kuzu-archived-pin-0-11-3-fork-or-migrate/view , Kuzu archived guide
- https://docs.falkordb.com/references/license , FalkorDB licensing FAQ
- https://www.postgresql.org/docs/current/ddl-rowsecurity.html , PostgreSQL row security policies
- https://neon.com/postgresql/postgresql-19/sql-pgq-graph-queries , SQL/PGQ reverted from PostgreSQL 19
- https://dev.to/ineron/your-postgresql-already-has-a-graph-engine-you-just-have-to-build-it-2ng7 , Postgres graph engine (self-run benchmark)
- https://pgxn.org/dist/pg_igraph/ , pg_igraph (vendor claim)
- https://github.com/pgvector/pgvector , pgvector README
- https://duckdb.org/community_extensions/extensions/duckpgq , DuckPGQ
- https://qdrant.tech/documentation/manage-data/multitenancy/ , Qdrant multitenancy
- https://github.com/oxigraph/oxigraph , Oxigraph
- https://typedb.com/blog/typedb-3-0-is-now-live , TypeDB 3.0
- https://blog.dgraph.io/post/relicensing-dgraph/ , Dgraph relicensing
