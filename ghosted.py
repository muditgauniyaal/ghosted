#!/usr/bin/env python3
"""ghosted: who actually texts first?

Reads a WhatsApp chat export (.txt) on your own machine and reports
who starts conversations, who double-texts, who replies fastest,
who sends the 2am messages and who always gets the last word.

100% local. No upload, no account, no AI. Your chats are yours;
this tool never phones home with them, because there is no home
to phone. Zero dependencies.
"""
from __future__ import annotations

import argparse
import collections
import html
import json
import re
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

__version__ = "0.1.0"

# Android: 12/12/2026, 10:15 pm - Name: message
#          12/12/26, 22:15 - Name: message
# iOS:     [12/12/2026, 10:15:30 PM] Name: message
LINE = re.compile(
    r"^\[?(?P<d>\d{1,2})/(?P<m>\d{1,2})/(?P<y>\d{2,4}),\s*"
    r"(?P<h>\d{1,2}):(?P<min>[0-5]\d)(?::(?P<s>\d{2}))?\s*(?P<ampm>[AaPp]\.?[Mm]\.?)?"
    r"\]?\s*(?:-\s*)?(?P<rest>.*)$")
SYSTEM_HINTS = ("messages and calls are end-to-end encrypted",
                "created group", "added you", "changed the subject",
                "security code changed", "joined using this group's invite link")


def _when(match, date_order: str) -> datetime:
    a, b = int(match["d"]), int(match["m"])
    # auto: a value over 12 can only be the day
    if date_order == "dmy" or (date_order == "auto" and a > 12):
        day, month = a, b
    elif date_order == "mdy" or (date_order == "auto" and b > 12):
        day, month = b, a
    else:  # ambiguous, default to day-first (most of the world)
        day, month = a, b
    year = int(match["y"])
    if year < 100:
        year += 2000
    hour = int(match["h"])
    ampm = (match["ampm"] or "").lower().replace(".", "")
    if ampm == "pm" and hour != 12:
        hour += 12
    if ampm == "am" and hour == 12:
        hour = 0
    return datetime(year, month, day, hour, int(match["min"]),
                    int(match["s"] or 0))


def parse(text: str, date_order: str = "auto") -> list[dict]:
    messages: list[dict] = []
    for raw in text.splitlines():
        line = raw.replace("\u200e", "").replace("\u202f", " ").strip("\ufeff")
        m = LINE.match(line)
        if m and ": " in m["rest"]:
            sender, body = m["rest"].split(": ", 1)
            if any(h in body.lower() for h in SYSTEM_HINTS):
                continue
            try:
                when = _when(m, date_order)
            except ValueError:
                continue
            messages.append({"when": when, "sender": sender.strip(),
                             "text": body.strip()})
        elif m:
            continue  # system line, no sender
        elif messages and line.strip():
            messages[-1]["text"] += "\n" + line.strip()  # multiline message
    messages.sort(key=lambda r: r["when"])
    return messages


def _median_minutes(values: list[float]):
    return round(statistics.median(values), 1) if values else None


def _fmt_minutes(v) -> str:
    if v is None:
        return "never replies"
    if v < 1:
        return f"{round(v * 60)}s"
    if v < 90:
        return f"{v:g} min"
    return f"{v / 60:.1f} hrs"


def analyze(messages: list[dict], gap_hours: float = 6.0) -> dict:
    if not messages:
        sys.exit("no messages found. Is that a WhatsApp .txt export?")
    gap = timedelta(hours=gap_hours)
    people: dict[str, dict] = {}
    def person(name):
        return people.setdefault(name, {
            "messages": 0, "words": 0, "starts": 0, "last_words": 0,
            "double_texts": 0, "night": 0, "questions": 0, "sorries": 0,
            "media": 0, "deleted": 0, "reply_minutes": []})
    longest_silence = timedelta(0)
    silence_broken_by = None
    for i, msg in enumerate(messages):
        p = person(msg["sender"])
        p["messages"] += 1
        p["words"] += len(msg["text"].split())
        p["night"] += msg["when"].hour < 5
        p["questions"] += msg["text"].count("?")
        p["sorries"] += len(re.findall(r"\b(sorry|my bad|apolog\w*)\b",
                                        msg["text"], re.I))
        low = msg["text"].lower()
        p["media"] += ("<media omitted>" in low or "image omitted" in low
                       or "video omitted" in low or "audio omitted" in low)
        p["deleted"] += ("this message was deleted" in low
                         or "you deleted this message" in low)
        if i == 0:
            p["starts"] += 1
            continue
        prev = messages[i - 1]
        delta = msg["when"] - prev["when"]
        if delta > longest_silence:
            longest_silence, silence_broken_by = delta, msg["sender"]
        if delta >= gap:
            p["starts"] += 1
            person(prev["sender"])["last_words"] += 1
        elif msg["sender"] == prev["sender"]:
            p["double_texts"] += 1
        else:
            p["reply_minutes"].append(delta.total_seconds() / 60)
    person(messages[-1]["sender"])["last_words"] += 1

    total = len(messages)
    for p in people.values():
        p["share_pct"] = round(100 * p["messages"] / total)
        p["avg_words"] = round(p["words"] / p["messages"], 1) if p["messages"] else 0
        p["median_reply"] = _fmt_minutes(_median_minutes(p["reply_minutes"]))
        p["median_reply_minutes"] = _median_minutes(p["reply_minutes"])
        del p["reply_minutes"], p["words"]

    # chase score: starts + double texts + last words, share of the pair total.
    # Only meaningful for 1:1 chats; for groups it is still shown per person.
    names = sorted(people, key=lambda n: -people[n]["messages"])
    verdict = "Balanced (rare, frame it)"
    chaser = None
    if len(names) == 2:
        def chase(name):
            p, q = people[name], people[names[1 - names.index(name)]]
            weights = {"starts": 0.45, "double_texts": 0.35, "last_words": 0.20}
            score = 0
            for key, w in weights.items():
                denom = p[key] + q[key]
                score += w * ((p[key] / denom) if denom else 0.5)
            return score
        scores = {n: chase(n) for n in names}
        chaser = max(scores, key=scores.get)
        lead = scores[chaser]
        if lead >= 0.72:
            verdict = f"{chaser} is doing the chasing"
        elif lead >= 0.60:
            verdict = f"{chaser} texts first more often than not"
        other = names[1 - names.index(chaser)]
        if people[other]["median_reply_minutes"] is not None and \
                people[chaser]["median_reply_minutes"] is not None and \
                people[other]["median_reply_minutes"] >= 10 * max(
                    people[chaser]["median_reply_minutes"], 0.1) and lead >= 0.6:
            verdict += f", and {other} replies on geological time"
    return {
        "messages": total,
        "people": {n: people[n] for n in names},
        "span_days": (messages[-1]["when"] - messages[0]["when"]).days,
        "first": str(messages[0]["when"].date()),
        "last": str(messages[-1]["when"].date()),
        "longest_silence_hours": round(longest_silence.total_seconds() / 3600, 1),
        "silence_broken_by": silence_broken_by,
        "gap_hours": gap_hours,
        "verdict": verdict,
        "chaser": chaser,
    }


def bar(pct_value: int) -> str:
    filled = round(pct_value / 5)
    return "█" * filled + "░" * (20 - filled)


def render_text(r: dict) -> str:
    lines = [f"\n  👻 GHOSTED  -  {r['messages']} messages, "
             f"{r['first']} to {r['last']} ({r['span_days']} days)\n",
             f"  Verdict: {r['verdict']}\n"]
    for name, p in r["people"].items():
        lines += [
            f"  {name}",
            f"    Messages      {bar(p['share_pct'])} {p['messages']} ({p['share_pct']}%)",
            f"    Starts chats  {p['starts']}   Last words {p['last_words']}   "
            f"Double-texts {p['double_texts']}",
            f"    Median reply  {p['median_reply']}   Avg length {p['avg_words']} words",
            f"    2am messages  {p['night']}   Questions {p['questions']}   "
            f"Sorries {p['sorries']}   Media {p['media']}   Deleted {p['deleted']}",
            "",
        ]
    lines.append(f"  Longest silence: {r['longest_silence_hours']} hrs, "
                 f"broken by {r['silence_broken_by']}")
    lines.append(f"  (a new conversation = {r['gap_hours']:g}+ hrs of silence)")
    lines.append("\n  Stats, not a verdict on anyone's worth. "
                 "Nothing was uploaded; this ran on your machine.\n")
    return "\n".join(lines)


def render_markdown(r: dict) -> str:
    out = [f"# 👻 Ghosted\n\n**Verdict: {r['verdict']}**\n",
           f"{r['messages']} messages, {r['first']} to {r['last']}.\n"]
    for name, p in r["people"].items():
        out.append(f"## {name}\n")
        out.append(f"- Messages: **{p['messages']}** ({p['share_pct']}%)")
        out.append(f"- Starts conversations: **{p['starts']}**, "
                   f"last words: **{p['last_words']}**, "
                   f"double-texts: **{p['double_texts']}**")
        out.append(f"- Median reply: **{p['median_reply']}**, "
                   f"avg length: **{p['avg_words']} words**")
        out.append(f"- 2am messages: **{p['night']}**, questions: "
                   f"**{p['questions']}**, sorries: **{p['sorries']}**\n")
    out.append(f"Longest silence: **{r['longest_silence_hours']} hrs**, "
               f"broken by **{r['silence_broken_by']}**.\n")
    out.append("Generated locally by [ghosted]"
               "(https://github.com/muditgauniyaal/ghosted). "
               "Nothing uploaded, ever.")
    return "\n".join(out)


def render_card(r: dict) -> str:
    rows, y = "", 150
    for name, p in list(r["people"].items())[:4]:
        rows += (f'<text x="32" y="{y}" class="name">{html.escape(name)}</text>'
                 f'<rect x="32" y="{y + 12}" width="520" height="14" rx="7" fill="#2a2a2a"/>'
                 f'<rect x="32" y="{y + 12}" width="{5.2 * p["share_pct"]:.0f}" height="14" rx="7" fill="#8b7bff"/>'
                 f'<text x="566" y="{y + 24}" class="score">{p["share_pct"]}%</text>'
                 f'<text x="32" y="{y + 52}" class="label">starts {p["starts"]} · '
                 f'double-texts {p["double_texts"]} · median reply {html.escape(p["median_reply"])}</text>')
        y += 86
    height = max(330, y + 40)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="{height}" viewBox="0 0 640 {height}">
<style>.title{{font:700 30px system-ui,sans-serif;fill:#fff}}
.verdict{{font:600 19px system-ui,sans-serif;fill:#c9c2ff}}
.name{{font:700 19px system-ui,sans-serif;fill:#fff}}
.label{{font:14px system-ui,sans-serif;fill:#aaa}}
.score{{font:15px ui-monospace,monospace;fill:#fff}}
.foot{{font:13px system-ui,sans-serif;fill:#888}}</style>
<rect width="640" height="{height}" rx="16" fill="#141414"/>
<text x="32" y="52" class="title">👻 Ghosted</text>
<text x="32" y="86" class="verdict">{html.escape(r["verdict"])}</text>
<text x="32" y="114" class="label">{r["messages"]} messages · {r["first"]} to {r["last"]}</text>
{rows}
<text x="32" y="{height - 22}" class="foot">Computed locally. Nothing uploaded, ever.</text>
</svg>
'''


def main(argv=None) -> None:
    p = argparse.ArgumentParser(
        prog="ghosted",
        description="Who actually texts first? WhatsApp export stats, 100% local.")
    p.add_argument("export", help="WhatsApp chat export .txt file")
    p.add_argument("--gap-hours", type=float, default=6.0,
                   help="silence that counts as a new conversation (default 6)")
    p.add_argument("--date-order", choices=["auto", "dmy", "mdy"], default="auto",
                   help="export date order if ambiguous (default auto, day-first)")
    p.add_argument("--markdown", action="store_true", help="shareable markdown report")
    p.add_argument("--json", action="store_true", help="machine-readable JSON")
    p.add_argument("--card", metavar="PATH", help="write a shareable SVG card to PATH")
    p.add_argument("--version", action="version", version=f"ghosted {__version__}")
    a = p.parse_args(argv)
    text = Path(a.export).read_text(encoding="utf-8", errors="replace")
    result = analyze(parse(text, a.date_order), gap_hours=a.gap_hours)
    if a.card:
        Path(a.card).write_text(render_card(result), encoding="utf-8")
        print(f"card written: {a.card}", file=sys.stderr)
    if a.json:
        print(json.dumps(result, indent=2))
    elif a.markdown:
        print(render_markdown(result))
    else:
        print(render_text(result))


if __name__ == "__main__":
    main()
