---
name: rag-ready-docs
description: Write documents already divided into meaningful, self-contained chunks for RAG, so no blind text splitter is needed later. Use whenever creating a document that will feed a knowledge base, vector database, semantic search, chatbot or AI assistant (product docs, FAQ, policies, procedures, support articles), even if the user never says "chunk". Also use to restructure an existing document for RAG. Triggers include "RAG için doküman yaz", "bilgi tabanı oluştur", "chunk'lara böl", "chatbot bunu okuyacak", "make this doc RAG-ready", "knowledge base article". Not for proposals, CVs, posts or slides meant only for human readers, nor for building the retrieval pipeline itself.
license: MIT
---

# RAG-ready documents

A retriever hands the model a few chunks, without the text around them. Automatic
splitters cut by length, so a chunk may hold half a rule, or say "this limit" with
no trace of which limit. While writing, you know where each idea starts and ends,
so mark the boundaries then and make every chunk readable on its own.

Write in the language the user wants for the document.

## Workflow

1. **List the questions** readers will ask, in their own words. Include awkward ones:
   comparisons, exceptions, "what if". Each distinct question is usually one chunk.
   This gives better boundaries than starting from an outline.
2. **Read the source as text first**, if there is one. Tables and columns extracted
   from a PDF or Word file are often scrambled, and everything built on them is wrong.
   Check it against itself too: recompute formulas and worked examples, and compare
   the text with its drawings.
3. **Write the document** in the format below, grouping the chunks under sections.
4. **Write the test questions** from step 1 to `doc.questions.jsonl` (see "Test
   questions").
5. **Check** and fix the errors. Judge each warning; some are fine to leave.
   ```bash
   python3 <skill-dir>/scripts/chunks.py check doc.md
   ```
6. **Look for lost facts** if there was a source, notes included. Judge each line it
   prints; converted drawings show up here too. It only looks for numbers and code
   that appear nowhere in the document, so an empty result is not proof.
   ```bash
   python3 <skill-dir>/scripts/chunks.py compare source.md doc.md
   ```
7. **Reread each chunk in isolation.** The script cannot judge meaning. Ask: if
   this were the only text I had, would I know what it is about, and could I
   answer its question correctly?
8. **Export** for indexing, next to the Markdown file:
   ```bash
   python3 <skill-dir>/scripts/chunks.py export doc.md -o doc.chunks.jsonl
   ```

Deliver all three files. The Markdown is the source; after an edit, export again.

If the user asks how to index or search the result, or why retrieval is failing, read
`references/rag-pipeline.md`. It covers which problems a document can fix and which
belong to the pipeline.

## Format

One Markdown file. An HTML comment opens each chunk, invisible when rendered, and
the chunk runs to the next marker. A heading comes right after the marker.

```markdown
---
doc_type: policy
updated: 2026-03-01
audience: customers
---
# Acme Kargo İade Rehberi

## İade koşulları

<!-- chunk: iade-suresi -->
### Acme Kargo'da iade süresi kaç gündür?

Acme Kargo müşterileri ürünü teslim aldıkları tarihten itibaren 14 gün içinde iade edebilir. Kampanyalı ürünlerde iade süresi 7 gündür.

<!-- chunk: iade-ucreti -->
### İade kargo ücretini kim öder?

Kusurlu ürünlerde iade kargo ücretini Acme Kargo öder. Diğer iadelerde ücret müşteriye aittir.
```

- **One line per paragraph.** A hard line break inside a sentence stays in the export
  and can break an exact phrase match.
- **One `#` title**, specific enough to identify the document. `##` headings group
  chunks and may have no text of their own. Any actual text must be in a chunk.
- **IDs** are unique, lowercase ASCII with hyphens, and describe the topic, not the
  position (`iade-suresi`, not `bolum-3`). Keep them unchanged when editing, so
  the index can update a chunk in place. The export prefixes the file name, so
  renaming the file changes every ID too.
- **Front matter** holds what people filter by: date, version, document type,
  department, who may see it. The export copies it to every chunk, because "last
  month's" or "sales team's" is reliable as a filter and unreliable as similarity.
  Use flat `key: value` lines and `[a, b]` lists. Prefer these names so documents
  stay consistent: `doc_type`, `version`, `valid_from`, `updated`, `department`,
  `audience`. Include only values you know. Front matter is not embedded, so also
  name a version in the title if answers depend on it.
- **Access.** Content for different audiences belongs in separate documents. If notes
  mix in something the audience should not see, leave it out and tell the user. If
  you cannot tell who the audience is and cannot ask, omit `audience` and say so.
- The export adds the title and heading path to each chunk's `embed_text`. That
  helps retrieval but does not excuse a vague body.

## What makes a good chunk

**One idea, complete.** Keep a rule with its exceptions, a claim with its
conditions, a term with its definition. A rule retrieved without its exception
produces a confidently wrong answer, which is worse than no answer.

**Names, not pointers.** Use the subject's full name at first mention in each chunk.
Avoid "yukarıda belirtildiği gibi", "bu yöntem" or "as mentioned above" when the
referent is in another chunk.
- Weak: "Bu süre kampanyalı ürünlerde 7 gündür."
- Good: "Acme Kargo'da kampanyalı ürünlerin iade süresi 7 gündür."

**Repeat small facts, link large ones.** If a chunk needs a short fact from
elsewhere, restate it in a clause. If it needs a whole explanation, name the other
topic: "İade ücretleri 'İade kargo ücretini kim öder?' başlığında açıklanır."

**The reader's words and the exact words.** A question or specific statement is a
better heading than "Genel Bilgiler" or "Detaylar". Where the official term differs
from what people say, use both once: "avans izin (ilk yıl dolmadan kullanılan izin)".
Write codes, product names and abbreviations exactly, in every chunk they concern,
since a search for "TS-999" must find that string. Expand an abbreviation once per
chunk.

**Repeat in a clause, not in a copy.** Near-identical chunks take each other's place in
the results. If two chunks answer the same question, merge them.

**Size follows meaning.** Aim for about 100-400 tokens. A larger chunk carries text
unrelated to the question, which distracts the model. Above 500, look for a second
idea; some embedding models also truncate near 512. Do not cut one idea to hit a
number, or pad a short complete answer. If the user names an embedding model or a
limit, pass it with `--max-tokens`. Overlap is unnecessary, because no
idea crosses a boundary.

**Start with what the document is.** Make the first chunk a short one that says what
the document covers and who it is for, naming the product or subject. It answers broad
questions ("what is NovaPOS?") that no detailed chunk matches. Two or three sentences
are enough; do not summarise the whole document.

**Relations are written down.** Search finds single chunks, not the link between them.
If people will compare A and B, or ask how many options exist, write a chunk that
answers that directly. An overview names the items and how they differ, and leaves
each item's details to its own chunk. Items people look up one at a time, such as
error codes, get a chunk each, however short.

**Structures stay whole.** Keep a table, code block or numbered procedure in one
chunk. Use Markdown tables, not HTML, and flatten merged or nested cells so each row
makes sense alone. Leave no cell empty: write "none", "not applicable" or "not
specified", whichever is true, because a gap can be read as any of them. Before a table, write one or two sentences saying what it covers
and naming its main terms, because rows of numbers match few questions. If one must be split, split tables by
row group and repeat the header; split procedures by phase, and state in each part
what must already be done.

A code with its own explanation or fix gets its own chunk. A plain name-to-code list
stays one table, introduced by a sentence naming the topics it covers.

**Drawings become text.** ASCII screens and flow diagrams are mostly noise in search.
Turn a screen into an ordered list of what it shows, and a flow into numbered steps.
Mark sample values as samples.

## Test questions

These let the user measure whether retrieval finds the right chunk (recall@k, MRR)
instead of guessing. One JSON object per line:

```json
{"question": "indirimden aldığım ayakkabıyı kaç güne kadar geri yollayabilirim", "chunks": ["doc#iade-suresi"]}
{"question": "yurt dışına iade yapabiliyor muyum", "chunks": []}
```

- `chunks` lists the IDs that answer the question, prefixed with the file name as in
  the export.
- Cover every chunk. Phrase questions as a user would type them, not as a copy of the
  heading, or the score will look better than real use.
- An empty list marks a likely question the document cannot answer. No retrieval
  method fixes missing content, so list these for the user.

Say that these are synthetic, and that real user questions should be added over time.

## Staying true to the source

This applies both to new documents written from notes and to existing ones. A RAG
system repeats whatever the chunk says as fact.

- Do not fill gaps with assumptions or outside knowledge. Tell the user what is
  missing.
- When sources contradict each other, do not pick a side silently. Ask the user if
  the answer is quick to get; otherwise say in the chunk that the point is not
  settled, and list it first in your reply. The same goes for a formula or example
  that is wrong: keep what the source says and state the problem. One short sentence
  at the end of the chunk is enough, because the note is searched too; put the
  reasoning in your reply.
- When a note can be read two ways, use the likelier reading and ask the user to
  confirm it, first the ones where the other reading would cause harm. For those, say
  in the chunk too that the point is unconfirmed.
- A clean check means the format is valid, not that the content is right. Do not
  present it as more than that.

When restructuring an existing document, keep its facts unchanged: rearrange,
resolve references and add markers. Save to a new file unless asked to overwrite.
Keep section numbers in the `##` headings if people cite them.

If the source already has clean headings and self-contained sections, say so: adding
markers, or an ordinary heading splitter with a size limit, may be enough.
