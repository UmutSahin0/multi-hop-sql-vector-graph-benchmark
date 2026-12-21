# Calder Wire Works · Operational archive

All companies, transactions, service calls and commercial terms are fictional. The records are English-language synthetic benchmark data. Do not use these terms for actual claims.

- `questions.json` contains an opaque ID and one question per case. The ID is for joining evaluation results. Pass only the question text to the answering system.
- `erp.sqlite` holds the operating records. Open this database read-only. The schema is in `schema.sql`. Amounts in integer cents refer to USD. A material posting identifies the feeder, consumed kilograms and either an incoming receipt or an internally made lot.
- `pdf/` contains exact copies of supplier documents from SQLite. Each file is one page.
- `derived/documents.jsonl` contains the extracted texts and their operational metadata. Row i corresponds to row i of `text.npy`. For text search encode the query with the E5 prefix `query: ` and normalize it. Document embeddings use `passage: `. Dot products give cosine similarities.
- `derived/nodes.jsonl` and `edges.jsonl` describe a directed graph over real records in this archive. Edges follow foreign keys except for tickets pointing to their visits. A material issue is a directed edge from the output to the consumed stock, including its feeder and mass. Node IDs join to documents when text exists. Structured records without free text remain available in the node metadata.
- `nodes.npy` uses the same row order as `nodes.jsonl`. These normalized graph embeddings use an undirected projection of the operational graph. They have a different dimension and coordinate space from the text embeddings.
- `encoding.json` in the derived directory identifies the model revision and embedding dimensions. Use NumPy with `allow_pickle=False`. The files are portable arrays, not a running database.
- `SHA256SUMS` lists the checksums of the archive contents. Keep scoring data and generation scripts outside retrieval indexes.
