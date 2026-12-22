# From document to answer: what the document can fix

Many figures in this field are vendors measuring their own method. Treat them as
reasons to try something, not as expected gains. Links are at the end.

## Which step is failing?

| Symptom | Step | Fix in the document | Fix in the pipeline |
|---|---|---|---|
| Tables or columns come out scrambled | 1. Parsing | Rewrite as flat Markdown tables | Structure-aware parser |
| Answer is split, or buried in unrelated text | 2. Chunking | One complete idea per chunk | Index the exported chunks; no second splitter |
| Chunk does not say what it is about | 3. Context | Name the subject; heading path | Embed `embed_text`; small-to-big |
| Good in English, weak in Turkish | 4. Embedding | - | Compare models on your own questions; TR-MTEB for candidates |
| Codes or names are missed | 5. Search | Write them exactly | Hybrid search: BM25 + embeddings, merged with RRF |
| Wrong period, team or version returned | 5. Search | Front matter | Metadata filter; enforce access here too |
| Vague, compound or follow-up questions fail | 6. Query | Use readers' words | Rewrite or split the query |
| Right chunk is in the top 20, not the top 5 | 7. Ranking | Merge near-duplicates | Reranking (adds latency) |
| Right chunk was given, answer still wrong | 8. Context | Keep exceptions with rules | Fewer chunks, sensible order |
| Answer is spread over several sources | 9. Agentic search | Write the comparison chunk | Let an agent search repeatedly |
| Question is about relations or themes | 10. Graph | State the relation | Knowledge graph, if relations are already structured |
| Nobody knows which step fails | 11. Measuring | Test questions | recall@k and MRR first, then faithfulness |

If no document holds the answer, none of the pipeline fixes help.

## Using the export

- `embed_text`: use for embeddings and for BM25.
- `text`: use when showing the passage. When giving chunks to the model, include
  `heading_path` as well.
- `source` + `section`: small-to-big. Search single chunks, then give the model the
  neighbours that share both values.
- `position`: put retrieved chunks from one source back in document order.
- `metadata`: filters. Apply access limits in the search itself, not in the prompt.
- `id`: upsert key. Delete IDs that are gone from a new export.
- `hash`: changes only when `embed_text` changes. Re-embed only those chunks.

## Order of work

1. Run the test questions through a simple pipeline and measure recall@k.
2. Look at the failures and find their step in the table.
3. Add the one method that addresses it, then measure again. Every method costs
   latency, money or indexing time, so do not add them all up front.

If the whole knowledge base is small (Anthropic suggests under about 200,000 tokens),
putting it all in the prompt may be simpler than RAG.

## Comparing with an ordinary splitter

Chunk IDs exist only in our export, so they cannot score another splitter. Do what
Chroma's `chunking_evaluation` does: label each question with the source excerpt that
answers it, and count it as found when the retrieved text contains that excerpt.
Compare at an equal token budget, not an equal number of chunks, or large chunks win.

Worth knowing: Docling's `HybridChunker` (parses PDF and Office files, splits on
structure with a real tokenizer, repeats table headers), Chonkie (many splitters),
ChunkLint (static checks on chunks from any splitter).

## Evidence behind the chunk rules

- **Structure over cleverness.** NVIDIA (2025) got the best average accuracy with
  page-level chunks. Vectara (2024) found that semantic chunking often did not beat
  fixed-size chunking on realistic documents.
- **Small, no overlap.** Chroma (2024): 800-token chunks with 400 overlap had 1.4%
  relevant tokens; 200 with none had 7%, at similar recall. Small synthetic dataset.
- **Context in the chunk.** Anthropic (2024): adding a short context to each chunk
  cut top-20 retrieval failures by 35%, with BM25 49%, with reranking 67%. Writing
  self-contained chunks aims at the same problem, but its gain has not been measured.
- **A limit.** A 2026 comparison found that added context helps search across a corpus
  and can hurt search inside one document. If all searches are within one long
  document, compare `text` with `embed_text`.
- **A small trial of this skill (December 2026).** One real Turkish spec section (about 7,000
  tokens), 30 questions. Questions answered within 1,000 retrieved tokens:

  | Chunks | BM25 | bge-m3 | Hybrid (RRF) |
  |---|---|---|---|
  | This skill, `embed_text` | 25 | 29 | 27 |
  | Heading splitter, 500-token cap | 25 | 28 | 28 |
  | Fixed 200 tokens, no overlap | 23 | 25 | 24 |
  | Fixed 800 tokens, 400 overlap | 21 | 18 | 21 |

  The skill and the heading splitter tie, so on a well-structured source do not promise
  better retrieval. Large overlapping chunks did worst throughout. What the rewrite
  clearly added was resolved references and seven contradictions or gaps found.
  Embedding only the last heading with `text` scored the same or slightly better than
  the full path (MRR 0.85 against 0.79 with bge-m3). That fits the limit above: inside
  one document the shared title only adds noise. Across many documents it is needed.

## Sources

- Chunk size and overlap: [Chroma, Evaluating Chunking Strategies for Retrieval](https://www.trychroma.com/research/evaluating-chunking)
- Semantic chunking: [Is Semantic Chunking Worth the Computational Cost?](https://arxiv.org/abs/2410.13070)
- Page-level chunks: [NVIDIA, Finding the Best Chunking Strategy](https://developer.nvidia.com/blog/finding-the-best-chunking-strategy-for-accurate-ai-responses/)
- Context in chunks, small knowledge bases: [Anthropic, Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval)
- Context across a corpus and inside one document: [Beyond Chunk-Then-Embed](https://arxiv.org/abs/2602.16974)
- Where RAG systems fail: [Seven Failure Points](https://arxiv.org/abs/2401.05856)
- Turkish embedding models: [TR-MTEB](https://aclanthology.org/2025.findings-emnlp.471/)
- Opening chunk and empty table cells: adapted from GitBook's [ai-readiness](https://skills.sh/gitbookio/docs-skills/ai-readiness) checks
- Tools: [chunking_evaluation](https://github.com/brandonstarxel/chunking_evaluation), [Docling](https://github.com/docling-project/docling), [Chonkie](https://github.com/feyninc/chonkie), [ChunkLint](https://github.com/prabhath004/chunkLint)
