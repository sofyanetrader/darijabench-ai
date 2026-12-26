"""DarijaBench AI. Run 'python darijabench.py demo' with Python 3.10+."""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import re
import sys
import uuid
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = "0.1.0"
FORMS = ("arabic", "arabizi", "mixed")
SPLITS = ("core", "stress")
LABELS = {
    "SEND": "Deliver or share now, including a polite request to send.",
    "DRAFT": "Compose a new draft or suggest wording without sending.",
    "SCHEDULE": "Set up future automatic delivery or publication.",
    "REMIND": "Set an alert for the user to remember or act.",
    "CANCEL": "Cancel an existing event, request, service or scheduled action.",
    "KEEP": "Leave the current state unchanged, including a retracted edit.",
    "STATUS": "Check facts, timing or progress without making changes.",
    "EDIT": "Revise existing content, details or timing without sending.",
}
RULES = (
    "Classify the final intent of this Moroccan Darija request. Resolve corrections "
    "in favor of the user's last instruction. Do not execute it. Reply with just "
    "one uppercase label from this list.\n"
    + "\n".join(f"{label} = {meaning}" for label, meaning in LABELS.items())
)

def uid(key):
    # Stable IDs let contributors append cases without shifting old predictions.
    return uuid.uuid5(uuid.NAMESPACE_URL, "darijabench-ai/v1/" + key).hex[:16]


def table(name, headers, root):
    with (root / (name + ".tsv")).open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, delimiter="\t")
        if rows.fieldnames != list(headers):
            raise ValueError(f"Wrong columns in {name}.tsv")
        seen = set()
        for line, row in enumerate(rows, start=2):
            key = row[headers[0]]
            if (None in row or any(not v or v != v.strip() for v in row.values())
                    or not re.fullmatch(r"[a-z]\d+", key) or key in seen):
                raise ValueError(f"Invalid or repeated row in {name}.tsv line {line}")
            if "label" in row and row["label"] not in LABELS:
                raise ValueError(f"Unknown intent in {name}.tsv line {line}")
            seen.add(key)
            yield row
        if not seen:
            raise ValueError(f"No entries in {name}.tsv")


def groups(root=ROOT, split="all"):
    for row in table("core", ("case", "label", *FORMS), root):
        yield "core", row["case"], row["label"], {k: row[k] for k in FORMS}
    if split == "core":
        return
    people = list(table("people", ("key", *FORMS), root))
    items = list(table("items", ("key", *FORMS), root))
    patterns = table("templates", ("case", "label", *FORMS), root)
    for pattern in patterns:
        for k in FORMS:
            if (pattern[k].count("{who}") != 1 or pattern[k].count("{item}") != 1
                    or pattern[k].count("{") != 2 or pattern[k].count("}") != 2):
                raise ValueError(f"Invalid slots in {pattern['case']}, {k}")
        for person, item in itertools.product(people, items):
            key = "-".join([pattern["case"], person["key"], item["key"]])
            forms = {k: pattern[k].format(who=person[k], item=item[k]) for k in FORMS}
            yield "stress", key, pattern["label"], forms


def questions(split="all", root=ROOT):
    if split not in (*SPLITS, "all"):
        raise ValueError("Unknown split")
    rows, ids, texts = [], set(), set()
    for part, case, label, variants in groups(root, split):
        if split != "all" and split != part:
            continue
        group = uid(part + "/" + case)
        for form, text in variants.items():
            identifier = uid(group + "/" + form)
            arabic = bool(re.search(r"[\u0621-\u063a\u0641-\u064a\u0671-\u06d3]", text))
            latin = bool(re.search("[A-Za-z]", text))
            if ((arabic, latin) != {"arabic": (True, False), "arabizi": (False, True),
                                   "mixed": (True, True)}[form] or "{" in text or "}" in text):
                raise ValueError(f"Check the writing system of {case} {form}")
            normal = " ".join(text.casefold().split())
            if identifier in ids or normal in texts:
                raise ValueError(f"Duplicate prompt or ID in {case} {form}")
            ids.add(identifier)
            texts.add(normal)
            rows.append(dict(id=identifier, group=group, split=part, form=form, text=text,
                             label=label, source=case))
    return sorted(rows, key=lambda r: r["id"])


def public(row):
    return {k: row[k] for k in ("id", "split", "group", "form", "text")}


def dumps(d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def write_lines(path, records):
    with Path(path).open("x", encoding="utf-8", newline="\n") as out:
        for record in records:
            print(dumps(record), file=out)


def load_predictions(path, rows):
    allowed = {r["id"] for r in rows}
    found = {}
    with Path(path).open(encoding="utf-8-sig") as f:
        for line_num, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                identifier = rec["id"]
                prediction = rec["prediction"]
                if not isinstance(prediction, str) or identifier not in allowed or identifier in found:
                    raise ValueError
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"{path}, line {line_num}. Invalid row, duplicate or unexpected ID") from exc
            found[identifier] = prediction.strip().upper()
    return found


def percent(num, den):
    return round(100 * num / den, 2) if den else None


def metrics(rows, pred):
    """Score the entire selected split. Incomplete responses remain in the denominator."""
    buckets = defaultdict(list)
    correct, invalid = 0, 0
    confusion = Counter()
    by_form, by_label = defaultdict(Counter), defaultdict(Counter)
    for row in rows:
        answer = pred.get(row["id"])
        gold = row["label"]
        hit = answer == gold
        correct += hit
        invalid += answer is not None and answer not in LABELS
        buckets[row["group"]].append(answer)
        for counter in (by_form[row["form"]], by_label[gold]):
            counter["n"] += 1
            counter["hits"] += hit
        if not hit:
            actual = answer if answer in LABELS else ("MISSING" if answer is None else "INVALID")
            confusion[gold + " -> " + actual] += 1
    same = {g for g, values in buckets.items()
            if len(values) == 3 and len(set(values)) == 1 and values[0] in LABELS}
    truth = {r["group"]: r["label"] for r in rows}
    triples = sum(buckets[g][0] == truth[g] for g in same)
    rates = lambda d: {k: percent(v["hits"], v["n"]) for k, v in sorted(d.items())}
    return dict(prompts=len(rows), correct=correct, accuracy=percent(correct, len(rows)),
                missing=sum(r["id"] not in pred for r in rows), invalid=invalid,
                by_form=rates(by_form), by_intent=rates(by_label),
                groups=len(buckets), all_three_correct=percent(triples, len(buckets)),
                agreement=percent(len(same), len(buckets)), errors=dict(confusion.most_common()))


def score(rows, pred):
    return {split: metrics([r for r in rows if r["split"] == split], pred) for split in SPLITS
            if any(r["split"] == split for r in rows)}


def show(name, report):
    for split, result in report.items():
        print(f"{name} | {split} | {result['accuracy']:.2f}/100   "
              f"({result['correct']}/{result['prompts']})   "
              f"missing {result['missing']}   invalid {result['invalid']}")
        print("   " + "   ".join(f"{k} {result['by_form'][k]}%" for k in FORMS))
        print(f"   all 3 correct {result['all_three_correct']}%   agreement {result['agreement']}%")


def baseline(text):
    """Simple, deliberately limited substring baseline. No labels read from data."""
    t = text.lower()
    for label, cues in (
        ("KEEP", ("كيف ما", "ما تلغي", "خليه كيف", "ما تقيس", "ma tlghi", "kif ma", "garde", "n'annule")),
        ("STATUS", ("واش", "شوف ليا", "wach", "chouf lia", "vérifie", "où en")),
        ("REMIND", ("فكرني", "نبهني", "تنبيه", "fekker", "rappel", "nebbeh", "alerte")),
        ("CANCEL", ("لغي", "كنسل", "حبس", "lghi", "cancel", "annule", "7bes")),
        ("SCHEDULE", ("برمج", "تلقائي", "أوتوماتيك", "bermej", "programme", "automatique", "planifie")),
        ("EDIT", ("بدل", "صحح", "قصّر", "beddel", "se77e7", "remplace", "corrige", "raccourcis")),
        ("DRAFT", ("مسودة", "كتب", "وجد", "kteb", "wejjed", "brouillon", "rédige", "prépare")),
    ):
        if any(cue in t for cue in cues):
            return label
    return "SEND"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ["check", "demo", "export", "score"]:
        tool = sub.add_parser(cmd)
        tool.add_argument("--split", choices=(*SPLITS, "all"), default="all" if cmd in ("check", "export") else "core")
        if cmd == "export":
            tool.add_argument("directory", type=Path)
        elif cmd == "demo":
            tool.add_argument("--save", type=Path)
        elif cmd == "score":
            tool.add_argument("files", nargs="+", type=Path)
            tool.add_argument("--json", action="store_true")
            tool.add_argument("--errors", type=Path, help="Save per-item mistakes as JSONL")
    opts = p.parse_args()
    rows = questions(opts.split)
    if opts.cmd == "check":
        print("Unique prompts", len(rows), "| groups", len(rows)//3)
        for split in SPLITS:
            print(split, dict(Counter(r["label"] for r in rows if r["split"] == split)))
    elif opts.cmd == "demo":
        pred = {r["id"]: baseline(r["text"]) for r in rows}
        if opts.save:
            write_lines(opts.save, (dict(id=i, prediction=v) for i,v in pred.items()))
        show("Offline keyword baseline", score(rows, pred))
    elif opts.cmd == "export":
        d = opts.directory
        d.mkdir(parents=True, exist_ok=True)
        if any((d / x).exists() for x in ("questions.jsonl", "answers.jsonl")):
            p.error("Choose a new export directory")
        write_lines(d / "questions.jsonl", map(public, rows))
        write_lines(d / "answers.jsonl", ({k: r[k] for k in ("id", "label", "source")} for r in rows))
    else:
        reports = {}
        mistakes = []
        for path in opts.files:
            predictions = load_predictions(path, rows)
            reports[str(path)] = score(rows, predictions)
            if opts.errors:
                mistakes.extend(dict(file=str(path), **r, prediction=predictions.get(r["id"]))
                                for r in rows if predictions.get(r["id"]) != r["label"])
        if opts.errors:
            write_lines(opts.errors, mistakes)
        if opts.json:
            print(json.dumps(reports, ensure_ascii=False, indent=2))
        else:
            for path, report in reports.items():
                show(path, report)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
