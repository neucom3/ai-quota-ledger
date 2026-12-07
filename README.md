# ai-quota-ledger

Track **AI subscriptions, credits and quota resets** in one small JSON file —
when each plan renews, when a credit expires, when a free quota resets — and
get warned *before* you lose money or access.

Usage meters (codeburn, tokscale, …) tell you what you already spent.
This tells you what is about to **run out**.

Single file, Python standard library only. Nothing to install, no accounts,
no network calls. Your data never leaves your machine.

## Why

If you juggle several AI services, the deadlines are scattered across
dashboards and emails:

- a subscription silently renews,
- prepaid API credits expire unused,
- a free-tier quota resets and you only notice when a job fails,
- an access key dies in the middle of a project.

One ledger, sorted by the nearest deadline, fixes that.

## Usage

```sh
# show everything, nearest deadline first
python3 ai_quota_ledger.py list

# show only what is expired or due soon (cron-friendly: exit 1 = attention)
python3 ai_quota_ledger.py check

# add entries
python3 ai_quota_ledger.py add --name "OpenAI API credits" --kind credit \
    --next 2027-01-31 --amount "$200" --note "API only"
python3 ai_quota_ledger.py add --name "Claude Max" --kind subscription \
    --next 2027-02-01 --amount "$20/mo" --cycle-months 1

# after a subscription renews, roll it one cycle forward
python3 ai_quota_ledger.py roll "Claude"

# remove entries (asks for confirmation)
python3 ai_quota_ledger.py remove "Claude"
```

Example `list` output:

```
[DUE    ] Example API credits   expires 2027-01-31 (in 1d)   $200  API only
[ok     ] Example AI Pro        renews  2027-03-02 (in 30d)  $20/mo
[ok     ] Sample cloud credit   expires 2028-01-30 (in 363d) ¥3,000/mo
```

Run `check` from cron once a day and mail/notify yourself when it exits 1.

## Data file

Resolution order: `--data PATH` > `$AIQL_DATA` > `~/.ai-quota-ledger/ledger.json`

```json
[
  {
    "name": "Example AI Pro",
    "kind": "subscription",
    "amount": "$20/mo",
    "next_on": "2027-02-01",
    "cycle_months": 1,
    "warn_days": 7,
    "note": ""
  }
]
```

| Field | Meaning |
| --- | --- |
| `kind` | `subscription` (renews) / `credit` (expires) / `quota` (resets) / `api_key` (expires) |
| `next_on` | Next renewal / expiry / reset date, `YYYY-MM-DD` |
| `cycle_months` | Subscriptions only: how far `roll` advances the date |
| `warn_days` | Warn when the deadline is this close (default 7) |
| `amount`, `note` | Free text, display only |

See [examples/ledger.sample.json](examples/ledger.sample.json).
**Do not commit your real ledger** — the shipped `.gitignore` already
excludes `ledger.json` anywhere in the repo.

Requires Python 3.9+.

## 日本語

AI サービスの**サブスク更新日・クレジットの失効・無料枠のリセット**を
1つの JSON に集めて、期限の近い順に表示し、切れる前に警告する道具です。

使用量を「測る」ツールは多いのに、期限を「管理する」ツールがなかったので
作りました。単一ファイル、Python 標準ライブラリのみ、通信なし。
データは自分のマシンから出ません。

```sh
python3 ai_quota_ledger.py list    # 全部を期限順に
python3 ai_quota_ledger.py check   # 期限切れ・間近だけ（cron 向け、要対応なら終了コード1）
python3 ai_quota_ledger.py add --name "…" --kind credit --next 2027-01-31 --amount "$200"
```

データファイルは `~/.ai-quota-ledger/ledger.json`（`--data` / `$AIQL_DATA` で変更可）。
実データは絶対にリポジトリへ commit しないでください（`.gitignore` で除外済み）。

## License

MIT — see [LICENSE](LICENSE).
