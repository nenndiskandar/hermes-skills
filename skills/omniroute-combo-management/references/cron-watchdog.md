# Cron watchdog: keep a combo filled with live real targets

Class of job: "combo X must always contain working models; models die and come back".
Runs unattended every few minutes (user picked **every 5m** for realtime), so it must be
idempotent, quiet when nothing changes, and never able to empty the combo.

## Script (no-agent cron mode)

`~/.hermes/scripts/anti-error-watchdog.py`, registered with:

```
hermes cron create "every 5m" \
  --name "anti-error watchdog (auto-probe per family)" \
  --script "anti-error-watchdog.py" \
  --no-agent \
  --deliver "telegram:TG-GROUP-ID:6321"
```

`hermes cron add` does NOT exist — the subcommand is `create` (aliases `add`) and the
schedule is the first POSITIONAL arg; `--schedule` is rejected by argparse.
`hermes cron remove` takes only `job_id` — there is no `--yes`.

## Flow

1. `GET /v1/models` → keep ids containing `/`, drop `auto/`, `no-think/`, `static-` prefixes
   (they are virtual namespaces, see pitfall 1 in SKILL.md).
2. Bucket ids into families by substring keyword (`FAMILIES` dict: glm, gemini, deepseek,
   qwen, kimi, claude, minimax, mimo, gemma, llama, gpt, particle). Sort each bucket by
   `context_length` ascending so the cheapest probe goes first.
3. `GET /api/providers` → build `prefix -> providerId`. This is the ONLY reliable way to
   get a real providerId; do not synthesize it from the model string.
4. Probe up to 3 candidates per family in a `ThreadPoolExecutor` (≤12 workers, 18s timeout,
   `max_tokens: 8`, prompt `OK`). First 200 per family wins.
5. Build `models` payload `[{id: f'<combo>-model-{i}', kind: 'model', model, providerId, weight: 0}]`,
   dedupe by `model`.
6. Compare the resulting id list to the JSON state file. Equal → exit 0 silently, no PUT, no
   Telegram message. This is what keeps a 5-minute schedule from spamming the channel.
7. Changed → `PUT /api/combos/<uuid>` with `name`, `strategy: 'priority'`, `models`. Abort
   (leave combo alone) if probing yielded zero models.
8. Report via `send_rich_report` and rewrite the state file.

State file: `~/.hermes/state/anti-error-watchdog.json` = `{models: [...], ts: epoch}`.
Deleting it forces the next run to treat everything as new (useful to re-test the report).

## Report format the user asked for

Native rich-message table through `~/.hermes/scripts/tg_rich.py`:

```python
sys.path.insert(0, '/root/.hermes/scripts')
from tg_rich import send_rich_report, send_rich_html
...
send_rich_report(f'anti-error combo · {len(new_list)} model',
                 ['#', 'Model', 'Provider'], rows, footer=footer_txt)
```

The user explicitly rejected the `**bold**`/pipe-Markdown table and the HTML `<b>` variant
("Bukan table", "Pakai sendRichMessage") — deliver `sendRichMessage` rich HTML, and keep a
plain-`sendMessage` fallback only for when the rich call itself raises.

## Pitfall: `no_agent` cron silent output is not a failure

Mode `no-agent` delivers script stdout directly; a run with no stdout is logged as
`Status: silent (empty output)` in `~/.hermes/cron/output/<job_id>/<timestamp>.md`. That is
the intended "nothing changed" path — check those files before concluding the job broke.
