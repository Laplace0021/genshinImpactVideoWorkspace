# Evidence-led knowledge graph
This is a database skeleton, not a completed lore audit. Empty CSVs are intentionally empty and do not mean a source has no lore. Populate them only after checking originals. Use UTF-8, stable IDs, ISO dates when known; store multiple relations/claims separately rather than one overloaded record. References should use a stable private source ID and exact locator (quest/dialogue line, archive item + version, book volume/page, etc.). Record an original short paraphrase; use source paths to preserve exact text privately. Do not automatically import later-version text.

- source_inventory.csv: one record per versioned source object or individual description. Distinguish duplicate/revised entries and include absent, discovered, inspected, linked, no_lore, excluded, or blocked status. Every artifact piece is its own source; every weapon and glider gets a source; book volumes and quest dialogue units get separate entries as necessary.
- entities.csv: one per entity, alias list and type; do not conflate aliases with unconfirmed identities.
- claims.csv: one independently verifiable assertion per row; exact source ID and locator mandatory for any confirmed/strong implication; supporting and contradictory claims stay separate.
- edges.csv: typed directed relation, evidence claim IDs, classification, uncertainty; thematic similarity is not causation.
- chronology.csv: historical time, range and relative order, uncertainty and sources.
- coverage.csv: report actual versioned inventory denominator and reviewed/linked/no-lore/excluded/blocked counts. Blank means not enumerated; zero only when measured. Reconcile statuses before claiming completion.
- reveal_ledger.csv: first mention, revisit, standalone episode, payoff, withheld details and prerequisite. This is editorial, not canon.
- decision ledger in studio/decisions.csv: record actual owner decisions and input revision. No self-approval.

Use immutable source IDs SRC-..., entity IDs ENT-..., claim IDs CLM-..., edge IDs EDGE-..., event IDs EVT-.... Separate exact version of source text from historical date described by that source. Do not use folder names or inferred titles as evidence.
