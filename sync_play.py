"""Synchronize the self-contained offline demo with the current core data."""
import json
from pathlib import Path
from darijabench import FORMS, VERSION, questions

PAGE = Path(__file__).with_name("play.html")
START = '<script type="application/json" id="samples">'
END = '</script>'


def update():
    groups = {}
    for row in questions("core"):
        item = groups.setdefault(row["source"], dict(key=row["source"], answer=row["label"]))
        item[row["form"]] = [row["id"], row["text"]]
    data = dict(version=VERSION, forms=FORMS, cases=[groups[k] for k in sorted(groups)])
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    prefix, block = PAGE.read_text(encoding="utf-8").split(START, 1)
    suffix = block.split(END, 1)[1]
    return prefix + START + encoded + END + suffix


if __name__ == "__main__":
    PAGE.write_text(update(), encoding="utf-8", newline="\n")
