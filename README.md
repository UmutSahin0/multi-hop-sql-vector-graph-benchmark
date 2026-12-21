# Retrieval by hop count

**I vibe-coded this entire project, from data preparation to evaluation.** I didn't have time to curate the datasets by hand.

**How many hops would it take for Graph RAG to beat SQL and vector search?** That's what I set out to find.

I never found a clear point where Graph RAG consistently pulled ahead. If anything, I came away with more confidence in SQL.

What surprised me most was how well Claude models handled multi-hop questions in earlier experiments. Using recursive CTEs and joins, Claude could follow chains of influence between authors and find connections through shared coauthors. I expected SQL to struggle much sooner.

Those earlier runs are outside this release. In the Debian experiment below, all four tools use the same Python algorithm to find shortest paths. The model's job is to identify the right packages and report the path with evidence.

## The Debian experiment

How often can a model identify two packages from their descriptions, find a shortest path between them and cite the field behind each step?

The Debian experiment uses **60 English questions, 63,436 package names and 299,188 directed links**. Each question was tried once with each of four toolsets, in independent Claude Haiku 5.5 sessions. The 16 pilot sessions are excluded.

[Full results in Turkish](experiments/exp14_debian/results/REPORT.md) · [Results by hop](experiments/exp14_debian/results/main/by_hop.csv) · [All 240 trials](experiments/exp14_debian/results/main/sessions.csv) · [Questions](experiments/exp14_debian/questions.json)

## What changed as paths got longer?

| Path length | SQLite | E5 vector search | Graph | Graph with structural vectors |
|---|---:|---:|---:|---:|
| 1–5 | 12/15 | **13/15** | 12/15 | 12/15 |
| 6–10 | 11/15 | **12/15** | 11/15 | 11/15 |
| 11–15 | 12/15 | **15/15** | 7/15 | 7/15 |
| 16–20 | 11/15 | **14/15** | 10/15 | 11/15 |
| Overall | 46/60 | **54/60** | 40/60 | 41/60 |

E5 returned both correct endpoints among the candidates on 58 questions. SQLite substring search did so on 50 and graph node search on 46. This accounts for much of the observed difference. The vector tool averaged 2.17 text searches per question.

All four implementations use exact breadth-first traversal. With the endpoints supplied, each found a valid shortest path on all 60 questions. Structural vectors order candidates within a layer. In that control they reduced the number of expanded nodes on 24 questions, increased it on 30 and left it unchanged on six.

**Limits.** These are exploratory results for these particular tools. A hop is a declared link between packages. It is not a model call. Optional links matter here. The shortest path uses `Suggests` on 54 questions. Topics change across groups and routes share nodes. The results do not establish a general database ranking or measure a fresh semantic search at every hop.

## Inspect or reproduce

Download [dashboard.html](experiments/exp14_debian/results/main/dashboard.html) and open it locally. The dashboard includes token use, latency, search effort and per-question outcomes. It works without a server, credentials or a model download.

To recheck the exported answers against the raw Debian fields, use Python 3.11 or later in a virtual environment. The commands below download the two pinned catalog files, build the local database and indexes, and replay the published scores. They do not make paid calls.

```sh
cd experiments/exp14_debian
python -m pip install -r requirements.txt
python download14.py
python corpus14.py
python replay14.py
python -m unittest discover
```

See the [task definition](experiments/exp14_debian/TASK.md), [protocol](experiments/exp14_debian/PLAN.md) and [build instructions](experiments/exp14_debian/README.md) for details. Keep evaluation keys, transcripts and reports out of model inputs. Live runs cost money. They require an Anthropic key and the locally cached E5 model. The published answers can be rescored without access to the private API logs.

## Related experiments

The study numbers follow the original research log. Each directory includes its own method and limitations. Most detailed reports are in Turkish. Different studies use different units of path length, so their scores should be read separately.

| Study | Question | Evidence |
|---|---|---|
| [14 · Debian](experiments/exp14_debian/README.md) | Can a model find the endpoints and document a shortest route? | [240 trials](experiments/exp14_debian/results/main/groups.csv) |
| [11 · Manufacturing](experiments/exp11_erp/README.md) | Can the model trace a supplier claim through a synthetic ERP? | [480 test questions](experiments/exp11_erp/results/report.md) and [shared model calls](experiments/exp11_erp/BENCHMARK.md) |
| [10 · RFC replacement chains](experiments/exp10_replacements/README.md) | What changes when a query contains only the starting reference? | [Retrieval results](experiments/exp10_replacements/results/report.md) |
| [9 · Bilingual RFC retrieval](experiments/exp9_dense/README.md) | How does guided retrieval differ across Turkish and English? | [Path and answer scores](experiments/exp9_dense/results/report.md) |

### Why two designs stopped at the pilot stage

[Study 12](experiments/exp12_agentic/README.md) exposed a token-budget failure. In 20 of 32 sessions all required evidence was retrieved, but no answer was submitted within budget. [Study 13](experiments/exp13_discovery/README.md) exposed a different problem. The entire text collection could be listed in seven pages. Neither study supports a performance ranking. Both are included because they explain later design choices and contain shared runner code.

## Provenance

These experiments were developed with AI-assisted coding and review. Automated checks and additional model reviews are described in the study notes. They are not external peer review.

The [MIT license](LICENSE) covers the project code. Original documents and catalog records retain their respective terms. Sources include the [RFC Editor](https://www.rfc-editor.org/series/rfc-download/) and [Debian Bookworm package catalog](https://deb.debian.org/debian/dists/bookworm/main/binary-amd64/). The public source package excludes downloaded archives, local databases, model weights, credentials and raw provider logs.
