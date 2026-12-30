#!/usr/bin/env python3
"""Manage the demo notes that ship with this vault. Python 3.8+, no packages.

    python3 DEMO/demo.py shift          move the demo dates so that they fit today
    python3 DEMO/demo.py remove         list what would be removed, change nothing
    python3 DEMO/demo.py remove --yes   move the demo notes to .trash/

Every demo note carries `Demo: true` in its frontmatter. `remove` also takes the
notes you made while trying the demo, meaning those that link to a demo note.
Read the list before you pass --yes.
"""
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
CONFIG = Path(__file__).resolve().parent / "demo.json"
QUEUE = VAULT / "Tasks/Pending/Proposed Tasks.md"
NAMES = VAULT / ".claude/skills/obsidian-process-meeting/known-names.md"
NOTE_FOLDERS = ["Companies", "People", "Projects", "Initiatives", "Tasks",
                "Meetings", "Sessions", "Resources"]

ISO_DATE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
COMPACT_DATE = re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)")
LINK = re.compile(r"\[\[(?:[^\]|#]*/)?([^\]|#/]+)")  # the note name, without its folder
BUCKET = re.compile(r"^\d{4}-wk\.\d{2}$")


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    path.write_text(text, encoding="utf-8")


def frontmatter(text):
    match = re.match(r"---\n(.*?)\n---", text, re.S)
    return match[1] if match else ""


def link_path(path):
    return path.relative_to(VAULT).with_suffix("").as_posix()


def notes():
    for folder in NOTE_FOLDERS:
        for path in sorted((VAULT / folder).rglob("*.md")):
            if path != QUEUE:
                yield path


def is_demo(path):
    return bool(re.search(r"^Demo: true\s*$", frontmatter(read(path)), re.M))


def queue_blocks(text):
    """Split the staging queue into its header and one block per meeting."""
    parts = re.split(r"(?m)^(?=### From )", text)
    return parts[0], parts[1:]


def block_meeting(block):
    match = LINK.search(block)
    return match[1].strip() if match else ""


# ------------------------------------------------------------------- shift

def workdays_between(start, end):
    """Signed count of workdays from start to end. 0 means the same day."""
    step = 1 if end > start else -1
    count, day = 0, start
    while day != end:
        day += dt.timedelta(step)
        if day.weekday() < 5:
            count += step
    return count


def add_workdays(start, count):
    step = 1 if count > 0 else -1
    day = start
    while count:
        day += dt.timedelta(step)
        if day.weekday() < 5:
            count -= step
    return day


def shift():
    config = json.loads(read(CONFIG))
    anchor, today = dt.date.fromisoformat(config["anchor"]), dt.date.today()
    demo = [p for p in notes() if is_demo(p)]
    if not demo:
        return print("No demo notes found.")
    if anchor == today:
        return print("The demo dates already fit today.")

    def moved(match, style):
        try:
            day = dt.date(*map(int, match.groups()))
        except ValueError:
            return match[0]
        return add_workdays(today, workdays_between(anchor, day)).strftime(style)

    def redate(text):
        text = ISO_DATE.sub(lambda m: moved(m, "%Y-%m-%d"), text)
        return COMPACT_DATE.sub(lambda m: moved(m, "%Y%m%d"), text)

    # Notes with a date in the name get a new name, so links to them change too.
    renamed = {p.stem: redate(p.stem) for p in demo if redate(p.stem) != p.stem}
    demo_names = {p.stem for p in demo}
    refiled = {}  # links that spell out the folder, as Related Transcripts does

    for path in demo:
        text = redate(read(path))
        target = path.with_name(redate(path.stem) + ".md")
        if BUCKET.match(path.parent.name):
            date = re.search(r"^Date: (\S+)", frontmatter(text), re.M)
            if date:
                day = dt.date.fromisoformat(date[1])
                week = f"{day.year}-wk.{day.isocalendar()[1]:02d}"
                target = path.parent.parent / week / target.name
        write(path, text)
        if target != path:
            target.parent.mkdir(parents=True, exist_ok=True)
            path.rename(target)
            refiled[link_path(path)] = link_path(target)
            prune(path.parent)

    if QUEUE.exists():
        header, blocks = queue_blocks(read(QUEUE))
        write(QUEUE, header + "".join(
            redate(b) if block_meeting(b) in demo_names else b for b in blocks))

    for path in notes():
        old = text = read(path)
        links = refiled if is_demo(path) else {**renamed, **refiled}
        for before, after in links.items():
            text = re.sub(r"\[\[" + re.escape(before) + r"(?=[\]|#])", "[[" + after, text)
        if text != old:
            write(path, text)

    config["anchor"] = today.isoformat()
    write(CONFIG, json.dumps(config, indent=2) + "\n")
    print(f"Moved the dates in {len(demo)} demo notes to fit {today}.")


# ------------------------------------------------------------------ remove

def prune(folder):
    """Delete a folder that has become empty, and its empty parents."""
    while folder != VAULT and folder.is_dir() and not any(
            f for f in folder.iterdir() if f.name != ".DS_Store"):
        shutil.rmtree(folder)
        folder = folder.parent


def remove(confirmed):
    config = json.loads(read(CONFIG))
    everything = list(notes())
    demo = [p for p in everything if is_demo(p)]
    names = {p.stem for p in demo} | set(config["made_by_the_demo_meeting"])

    def from_demo(path):
        text = read(path)
        return (path.stem in names
                or re.search(r"^granola_(id|ref): demo-", frontmatter(text), re.M)
                or any(link.strip() in names for link in LINK.findall(text)))

    yours = [p for p in everything if p not in demo and from_demo(p)] if demo else []
    names |= {p.stem for p in yours}
    if not demo:
        return print("No demo notes found.")

    print(f"Demo notes ({len(demo)}):")
    for path in demo:
        print("  ", path.relative_to(VAULT))
    print(f"\nNotes that link to a demo note ({len(yours)}):")
    for path in yours:
        print("  ", path.relative_to(VAULT))
    if not confirmed:
        return print("\nNothing changed. If a note above is your own work, take its demo"
                     "\nlinks out first. Then run: python3 DEMO/demo.py remove --yes")

    trash = VAULT / ".trash" / f"demo-{dt.datetime.now():%Y%m%d-%H%M%S}"
    for path in demo + yours:
        target = trash / path.relative_to(VAULT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target))
        prune(path.parent)

    if QUEUE.exists():
        header, blocks = queue_blocks(read(QUEUE))
        kept = [b for b in blocks if block_meeting(b) not in names]
        write(QUEUE, (header + "".join(kept)).rstrip() + "\n")
    if NAMES.exists():
        rows = read(NAMES).splitlines(keepends=True)
        write(NAMES, "".join(r for r in rows if not (
            r.startswith("|") and any(link in names for link in LINK.findall(r)))))
    print(f"\nMoved {len(demo) + len(yours)} notes to {trash.relative_to(VAULT)}."
          "\nYou can delete the DEMO folder now.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["shift"]:
        shift()
    elif args in (["remove"], ["remove", "--yes"]):
        remove("--yes" in args)
    else:
        sys.exit(__doc__)
