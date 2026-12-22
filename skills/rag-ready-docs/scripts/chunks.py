#!/usr/bin/env python3
"""Check, export or compare a chunk-marked Markdown document. Stdlib only.

  chunks.py check doc.md [--max-tokens 500]
  chunks.py export doc.md [-o doc.chunks.jsonl] [--max-tokens 500]
  chunks.py compare source.md doc.md     what the source has and doc.md lacks

If doc.questions.jsonl sits next to doc.md, its chunk IDs are checked too.
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

MARKER = re.compile(r"^\s*<!--\s*chunk:\s*(.*?)\s*-->\s*$")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
VALID_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# References that usually point outside the chunk.
POINTERS = re.compile(
    r"\b(yukarıda(ki\w*)?|aşağıda(ki\w*)?|(önceki|sonraki|bir önceki|bir sonraki) (bölüm|başlık|madde)\w*"
    r"|daha önce (belirt|bahset|anlat|açıkla)\w*"
    r"|as (mentioned|described|noted|discussed) (above|earlier|before)|see (above|below)"
    r"|(previous|next|preceding|following) section)\b", re.I)
OPENERS = re.compile(
    r"^(bu|bunlar|bunun|bunu|buna|şu|o|onlar|ayrıca|ancak|this|these|those|it|they"
    r"|however|additionally|also)\b", re.I)


# "The table below" is fine when the table is in the same chunk.
LOCAL_POINTER = re.compile(
    r"\b(aşağıdaki\w* (tablo|liste|kod|örnek|adım|şema)\w*"
    r"|(table|list|code|example|steps) below)\b", re.I)
STRUCTURE = re.compile(r"(?m)^\s*(\||```|~~~|[-*] |\d+\. )")


def estimate_tokens(text):
    """Rough count: 3 characters per token, on the high side for most text."""
    return math.ceil(len(text) / 3)


def parse_value(raw):
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        return [v.strip().strip("\"'") for v in raw[1:-1].split(",") if v.strip()]
    return raw.strip("\"'")


def parse(text):
    """Return (title, metadata, chunks, errors)."""
    lines = text.lstrip("\ufeff").splitlines()
    title, metadata, chunks, errors, stack = None, {}, [], [], []
    start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is None:
            errors.append((1, "front matter is never closed"))
        else:
            start = end + 1
            for i in range(1, end):
                if not lines[i].strip() or lines[i].lstrip().startswith("#"):
                    continue
                if m := re.match(r"^([\w-]+):\s*(\S.*)$", lines[i]):
                    metadata[m[1]] = parse_value(m[2])
                else:
                    errors.append((i + 1, "front matter must be flat 'key: value' lines"))
    current = None
    fence = None
    for number, line in enumerate(lines[start:], start + 1):
        match = FENCE.match(line)
        heading = marker = None
        if fence:
            if (match and match[1][0] == fence[0] and len(match[1]) >= len(fence)
                    and not match[2].strip()):
                fence = None
        elif match:
            fence = match[1]
        else:
            marker, heading = MARKER.match(line), HEADING.match(line)
        if marker:
            current = {"id": marker[1], "line": number, "path": None, "body": []}
            chunks.append(current)
            continue
        if heading:
            level, name = len(heading[1]), heading[2]
            if level == 1:
                if title is not None:
                    errors.append((number, "more than one '#' title"))
                title = title or name
            stack = [h for h in stack if h[0] < level] + [(level, name)]
            if current and current["path"] is None and not "".join(current["body"]).strip():
                current["path"] = [h[1] for h in stack]
                current["level"] = level
                continue
            if current and level <= current.get("level", 0):
                current = None  # a new section heading closes the chunk
                continue
        if current:
            current["body"].append(line)
        elif line.strip() and not heading:
            errors.append((number, "text outside any chunk; it would not be indexed"))
    if fence:
        errors.append((len(lines), "code block is never closed"))
    for chunk in chunks:
        chunk["text"] = "\n".join(chunk.pop("body")).strip()
        chunk["path"] = chunk["path"] or []
    return title, metadata, chunks, errors


def embed_text(chunk):
    return " > ".join(chunk["path"]) + "\n\n" + chunk["text"]


def check(title, chunks, errors, max_tokens):
    errors, warnings, seen = list(errors), [], {}
    if not title:
        errors.append((1, "no '#' title"))
    if not chunks:
        errors.append((1, "no '<!-- chunk: id -->' markers"))
    for c in chunks:
        where = c["line"]
        if not VALID_ID.match(c["id"]):
            errors.append((where, f"id '{c['id']}' must be lowercase ASCII words joined by hyphens"))
        if c["id"] in seen:
            errors.append((where, f"id '{c['id']}' already used on line {seen[c['id']]}"))
        seen.setdefault(c["id"], where)
        if not c["path"]:
            errors.append((where, f"{c['id']}: no heading right after the marker"))
        if not c["text"]:
            errors.append((where, f"{c['id']}: empty chunk"))
            continue
        size = estimate_tokens(embed_text(c))
        if size > max_tokens:
            warnings.append((where, f"{c['id']}: ~{size} tokens, over {max_tokens}; does it hold two ideas?"))
        prose = re.sub(r"(?ms)^\s*(`{3,}|~{3,}).*?^\s*\1\s*$", "", c["text"])
        if m := OPENERS.match(prose.strip()):
            warnings.append((where, f"{c['id']}: opens with '{m[0]}'; name the subject instead"))
        pointed = LOCAL_POINTER.sub("", prose) if STRUCTURE.search(c["text"]) else prose
        for m in POINTERS.finditer(pointed):
            warnings.append((where, f"{c['id']}: '{m[0]}' may point outside the chunk"))
        if re.search(r"<table\b", prose, re.I):
            warnings.append((where, f"{c['id']}: HTML table; use a Markdown table"))
        if prose.lstrip().startswith("|"):
            warnings.append((where, f"{c['id']}: starts with a table; say first what it covers"))
        rows = re.findall(r"(?m)^\s*\|.*\|\s*$", prose)
        if len(rows) > 1 and not any(re.fullmatch(r"[\s|:-]+", r) for r in rows):
            warnings.append((where, f"{c['id']}: table rows without a header row"))
        in_body = False
        for line in prose.splitlines():
            if not line.strip().startswith("|"):
                in_body = False
            elif re.fullmatch(r"[\s|:-]+", line) and "-" in line:
                in_body = True
            elif in_body:
                cells = re.split(r"(?<!\\)\|", line.strip())[1:]
                if len(cells) > 1 and not cells[-1].strip():
                    cells.pop()  # after the closing pipe
                if any(not cell.strip() for cell in cells):
                    warnings.append((where, f"{c['id']}: empty table cell; say none, not applicable or not specified"))
                    break
    words = [set(re.findall(r"\w+", c["text"].casefold())) for c in chunks]
    for i, c in enumerate(chunks):
        for j in range(i):
            union = words[i] | words[j]
            if union and len(words[i] & words[j]) / len(union) >= 0.8:
                warnings.append((c["line"], f"{c['id']}: nearly the same as {chunks[j]['id']}; merge them?"))
    return sorted(errors), sorted(warnings)


def check_questions(path, stem, chunks):
    """Return (errors, warnings, question count, unanswered count)."""
    errors, warnings, covered, total, unanswered = [], [], set(), 0, 0
    ids = {f"{stem}#{c['id']}": c for c in chunks}
    headings = {c["path"][-1].casefold() for c in chunks if c["path"]}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            question, expected = row["question"], row["chunks"]
            if not isinstance(question, str) or not isinstance(expected, list):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            errors.append((number, 'expected {"question": "...", "chunks": ["file#id"]}'))
            continue
        total += 1
        unanswered += not expected
        for chunk_id in expected:
            if chunk_id in ids:
                covered.add(chunk_id)
            else:
                errors.append((number, f"no chunk with id '{chunk_id}'"))
        if question.strip().casefold() in headings:
            warnings.append((number, "copies a heading; phrase it as a user would"))
    for chunk_id in ids:
        if chunk_id not in covered:
            warnings.append((1, f"no question covers '{chunk_id}'"))
    return errors, warnings, total, unanswered


def compare(source, doc):
    """List numbers, `code` and code lines of the source that the doc lacks."""
    def squash(text):
        return re.sub(r"\s+", "", text)

    # Section numbers in headings are not facts.
    source = re.sub(r"(?m)^(#+)\s+[\d.]+\s", r"\1 ", source)
    target = squash(doc)
    number = r"(?<![\w.,])\d+(?:[.,:_/]\d+)*"
    numbers = {n.replace(",", ".") for n in re.findall(number, doc)}
    missing, fence = [], False
    for line_no, line in enumerate(source.splitlines(), 1):
        if FENCE.match(line):
            fence = not fence
            continue
        lost = [n for n in re.findall(number, line) if n.replace(",", ".") not in numbers]
        lost += [f"`{c}`" for c in re.findall(r"`([^`]+)`", line) if squash(c) not in target]
        drawing = re.search(r"[\u2500-\u259f]", line)
        if fence and re.search(r"\w", line) and not drawing and squash(line) not in target:
            lost.append("code line")
        if lost:
            missing.append((line_no, ", ".join(dict.fromkeys(lost)), line.strip()[:90]))
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "export", "compare"])
    parser.add_argument("file", type=Path)
    parser.add_argument("doc", type=Path, nargs="?", help="for compare: the rewritten document")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--max-tokens", type=int, default=500)
    args = parser.parse_args()

    if (args.command == "compare") != (args.doc is not None):
        parser.error("compare takes two files; check and export take one")
    if args.command == "compare":
        missing = compare(args.file.read_text(encoding="utf-8"), args.doc.read_text(encoding="utf-8"))
        for line, lost, text in missing:
            print(f"{args.file.name}:{line}: not in {args.doc.name}: {lost} | {text}")
        print(f"{len(missing)} source lines to look at", file=sys.stderr)
        return

    title, metadata, chunks, problems = parse(args.file.read_text(encoding="utf-8"))
    errors, warnings = check(title, chunks, problems, args.max_tokens)
    for kind, items in (("ERROR", errors), ("warning", warnings)):
        for line, message in items:
            print(f"{args.file.name}:{line}: {kind}: {message}", file=sys.stderr)
    sizes = [estimate_tokens(embed_text(c)) for c in chunks]
    if sizes:
        print(f"{len(chunks)} chunks, ~{min(sizes)}-{max(sizes)} tokens each (estimate); "
              f"{len(errors)} errors, {len(warnings)} warnings", file=sys.stderr)
    questions = args.file.with_suffix(".questions.jsonl")
    if questions.exists():
        q_errors, q_warnings, total, unanswered = check_questions(questions, args.file.stem, chunks)
        for kind, items in (("ERROR", q_errors), ("warning", q_warnings)):
            for line, message in items:
                print(f"{questions.name}:{line}: {kind}: {message}", file=sys.stderr)
        print(f"{total} questions, {unanswered} not answered by the document; "
              f"{len(q_errors)} errors, {len(q_warnings)} warnings", file=sys.stderr)
        errors += q_errors
    else:
        print(f"note: no {questions.name}; test questions not checked", file=sys.stderr)
    if errors:
        sys.exit(1)
    if args.command == "export":
        output = args.output or args.file.with_suffix(".chunks.jsonl")
        with output.open("w", encoding="utf-8") as f:
            for position, (c, size) in enumerate(zip(chunks, sizes), 1):
                f.write(json.dumps({
                    "id": f"{args.file.stem}#{c['id']}",
                    "source": args.file.name,
                    "title": title,
                    "heading_path": c["path"],
                    "section": " > ".join(c["path"][:-1]),
                    "position": position,
                    "metadata": metadata,
                    "text": c["text"],
                    "embed_text": embed_text(c),
                    "approx_tokens": size,
                    "hash": hashlib.sha256(embed_text(c).encode()).hexdigest()[:16],
                }, ensure_ascii=False) + "\n")
        print(f"wrote {output}", file=sys.stderr)


if __name__ == "__main__":
    main()
