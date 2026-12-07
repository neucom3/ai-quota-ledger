#!/usr/bin/env python3
"""ai_quota_ledger.py — track AI subscriptions, credits and quota resets.

One JSON file holds every plan you pay for (or get for free): when it renews,
when a credit expires, when a quota resets. `list` shows everything sorted by
the nearest deadline; `check` prints only what is expired or due soon and is
meant to run from cron.

Data file resolution order:
  --data PATH  >  $AIQL_DATA  >  ~/.ai-quota-ledger/ledger.json

Entry fields:
  name         display name, e.g. "Claude Max"
  kind         subscription | credit | quota | api_key
  amount       free-text amount, e.g. "¥3,000/mo" or "$200" (display only)
  next_on      next renewal / expiry / reset date, YYYY-MM-DD
  cycle_months for subscriptions: roll `next_on` forward by this many months
  warn_days    warn when the deadline is this many days away (default 7)
  note         free text

Usage:
  ai_quota_ledger.py list
  ai_quota_ledger.py check
  ai_quota_ledger.py add --name "OpenAI credits" --kind credit \
      --next 2027-01-31 --amount "$200" --note "API only"
  ai_quota_ledger.py roll "Claude"      # advance a subscription one cycle
  ai_quota_ledger.py remove "Claude"    # delete matching entries (asks first)

Exit codes: list/add/roll/remove -> 0 ok, 2 bad input.
check -> 0 nothing needs attention, 1 something is expired or due soon.
"""

import argparse
import calendar
import json
import os
import sys
from datetime import date

VERBS = {"subscription": "renews", "credit": "expires", "quota": "resets",
         "api_key": "expires"}
DEFAULT_WARN_DAYS = 7


def data_path(cli_value):
    if cli_value:
        return cli_value
    env = os.environ.get("AIQL_DATA")
    if env:
        return env
    return os.path.expanduser("~/.ai-quota-ledger/ledger.json")


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise SystemExit(f"{path}: top level must be a JSON list")
    return data


def save(path, entries):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")


def parse_day(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise SystemExit(f"bad date (want YYYY-MM-DD): {text!r}")


def add_months(d, months):
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def status_of(entry, today):
    days = (parse_day(entry["next_on"]) - today).days
    warn = int(entry.get("warn_days", DEFAULT_WARN_DAYS))
    if days < 0:
        return days, "EXPIRED"
    if days <= warn:
        return days, "DUE"
    return days, "ok"


def fmt_row(entry, today):
    days, status = status_of(entry, today)
    verb = VERBS.get(entry.get("kind", "subscription"), "renews")
    when = "today" if days == 0 else f"in {days}d" if days > 0 else f"{-days}d ago"
    amount = entry.get("amount", "")
    note = entry.get("note", "")
    tail = f"  {note}" if note else ""
    return (f"[{status:7}] {entry['name']:<28} {verb:<7} "
            f"{entry['next_on']} ({when})  {amount}{tail}")


def sorted_entries(entries, today):
    return sorted(entries, key=lambda e: parse_day(e["next_on"]))


def cmd_list(args):
    entries = load(args.data)
    today = date.today()
    if not entries:
        print("no entries yet — add one with `add`")
        return 0
    for e in sorted_entries(entries, today):
        print(fmt_row(e, today))
    return 0


def cmd_check(args):
    entries = load(args.data)
    today = date.today()
    hot = [e for e in sorted_entries(entries, today)
           if status_of(e, today)[1] != "ok"]
    for e in hot:
        print(fmt_row(e, today))
    return 1 if hot else 0


def cmd_add(args):
    entries = load(args.data)
    entry = {
        "name": args.name,
        "kind": args.kind,
        "amount": args.amount or "",
        "next_on": parse_day(args.next).isoformat(),
        "warn_days": args.warn_days,
        "note": args.note or "",
    }
    if args.cycle_months:
        entry["cycle_months"] = args.cycle_months
    entries.append(entry)
    save(args.data, entries)
    print(f"added: {fmt_row(entry, date.today())}")
    return 0


def find_matches(entries, needle):
    n = needle.lower()
    return [e for e in entries if n in e["name"].lower()]


def cmd_roll(args):
    entries = load(args.data)
    matches = find_matches(entries, args.name)
    if len(matches) != 1:
        raise SystemExit(f"roll needs exactly one match, got {len(matches)}")
    e = matches[0]
    months = e.get("cycle_months")
    if not months:
        raise SystemExit(f"{e['name']}: no cycle_months set, cannot roll")
    e["next_on"] = add_months(parse_day(e["next_on"]), int(months)).isoformat()
    save(args.data, entries)
    print(f"rolled: {fmt_row(e, date.today())}")
    return 0


def cmd_remove(args):
    entries = load(args.data)
    matches = find_matches(entries, args.name)
    if not matches:
        raise SystemExit("no matching entry")
    for e in matches:
        print(f"remove? {fmt_row(e, date.today())}")
    if input("type 'yes' to confirm: ").strip() != "yes":
        print("aborted")
        return 0
    doomed = {id(e) for e in matches}
    save(args.data, [e for e in entries if id(e) not in doomed])
    print(f"removed {len(matches)} entr{'y' if len(matches) == 1 else 'ies'}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="ai_quota_ledger.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", help="path to ledger.json")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list").set_defaults(fn=cmd_list)
    sub.add_parser("check").set_defaults(fn=cmd_check)

    pa = sub.add_parser("add")
    pa.add_argument("--name", required=True)
    pa.add_argument("--kind", required=True, choices=sorted(VERBS))
    pa.add_argument("--next", required=True, dest="next", help="YYYY-MM-DD")
    pa.add_argument("--amount", default="")
    pa.add_argument("--cycle-months", type=int, default=None)
    pa.add_argument("--warn-days", type=int, default=DEFAULT_WARN_DAYS)
    pa.add_argument("--note", default="")
    pa.set_defaults(fn=cmd_add)

    pr = sub.add_parser("roll")
    pr.add_argument("name", help="substring of the entry name")
    pr.set_defaults(fn=cmd_roll)

    pd = sub.add_parser("remove")
    pd.add_argument("name", help="substring of the entry name")
    pd.set_defaults(fn=cmd_remove)

    args = p.parse_args(argv)
    args.data = data_path(args.data)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
