# Agent Skills

Agent skills by [Cihan Tamyıldırım](https://github.com/ctamyildirim), for Claude Code and other agents that read `SKILL.md`.

| Skill | What it does |
|---|---|
| [rag-ready-docs](skills/rag-ready-docs) | Writes documents already divided into self-contained chunks for RAG |

## Install

```bash
npx skills add ctamyildirim/agent-skills --skill rag-ready-docs
```

Leave out `--skill` to choose from the whole list.

## rag-ready-docs

A retriever gives the model a few chunks without the text around them. Splitting by length can cut a rule from its exception, or leave "this limit" with no trace of which limit. This skill has the agent mark chunk boundaries while it writes, and makes each chunk readable on its own.

Ask for something like:

> Write a returns policy for our support chatbot from these notes.

> Make this spec RAG-ready. Don't lose any information.

You get three files:

| File | Purpose |
|---|---|
| `doc.md` | The document. Chunk markers are HTML comments, invisible when rendered. |
| `doc.chunks.jsonl` | Chunks to index, with heading path, metadata, stable ID and content hash |
| `doc.questions.jsonl` | Test questions with the chunks that answer them, for measuring recall@k |

A chunk looks like this:

```markdown
<!-- chunk: return-window -->
### How many days do I have to return an Acme product?

Acme customers can return a product within 14 days of delivery. For discounted products the return window is 7 days.
```

The agent also reports contradictions, wrong formulas and missing information in the source instead of quietly filling them in.

### The script

`scripts/chunks.py` needs Python 3.9 or later and nothing else.

```bash
python3 chunks.py check doc.md               # format errors and likely problems
python3 chunks.py export doc.md              # write doc.chunks.jsonl
python3 chunks.py compare source.md doc.md   # numbers and code lost in a rewrite
```

### Limits

- It prepares documents. It does not create embeddings or run a search.
- Token counts are estimates (three characters per token).
- Warnings about phrases such as "as mentioned above" cover English and Turkish only.
- Do not expect better retrieval on a document that already has clean headings. In a small trial (one Turkish spec, 30 questions) it tied with a plain heading splitter, and both beat fixed-size chunks. [Details](skills/rag-ready-docs/references/rag-pipeline.md#evidence-behind-the-chunk-rules)

## Development

```bash
python3 -m unittest discover tests
```

## License

[MIT](LICENSE)
