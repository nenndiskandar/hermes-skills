# BengkelKu Health Audit + Improvement Review

Checklist for a status sweep or a `saran perbaikan` pass. Run every read in ONE batched call; report deltas, not the process.

## Sweep battery

```bash
cd /root/oto-dashboard
systemctl is-enabled oto-dashboard; systemctl is-active oto-dashboard
ss -tlnp | grep :3007
curl -s --max-time 8 http://127.0.0.1:3007/health; curl -sk --max-time 12 https://oto.DOMAIN-NENDI-WEB-ID/health
curl -s http://127.0.0.1:3007/api/check-update; curl -s http://127.0.0.1:3007/api/download-info
grep -E 'versionCode|versionName' /root/bengkel-app/android/app/build.gradle
ls -l --time-style=+%m-%d_%H:%M data/motors.json public/bengkelku/index.html public/BengkelKu.apk
timeout 30 python3 scripts/sync_bengkel_app.py
crontab -l
```

## Interpretation

| Reading | Healthy | If not |
|---|---|---|
| `systemctl is-enabled` / `is-active` | `enabled` / `active` | re-enable + start; never kill the manual `:3007` node before that |
| `ss :3007` | `0.0.0.0:3007` LISTEN | a second listener/cwd means the manual process is still around |
| `/health` local + public | `{"success":true,...,"count":N}` equal | compare against `len(json.load(open('data/motors.json')))`, never a literal |
| `/api/check-update` `hash` | equals `DATA_HASH` in `public/bengkelku/index.html` + `bengkel-app/www/index.html` | re-inject the DB into both HTMLs and bump `sw.js VERSION` |
| `/api/download-info` | `versionCode` == `bengkel-app/android/app/build.gradle`, `count` == motors len | version regex broke and a fallback is being served |
| `sync_bengkel_app.py` | `No change — skip rebuild` | data drifted from the injected `var DB` — an APK rebuild is pending |
| APK `mtime` vs `public/bengkelku/index.html` mtime | APK newer or equal | APK is stale: users never got the newest UI |
| crontab | only `0 */6 * * * scripts/run_sync.sh` (local) | an unexpected entry may be the WAF source |

## APK freshness probe

`versionCode`, `mtime` and embedded row count all survive a stale build — the only proof is the bytes:

```python
import zipfile
sp = zipfile.ZipFile('public/BengkelKu.apk').read('assets/public/index.html')
www = open('/root/bengkel-app/www/index.html','rb').read()
print('apk==www', sp==www, 'len', len(sp), len(www), 'rows', sp.count(b'"m":'))
for m in (b'DATA_HASH', b'persamaanBody', b'id="toast"', b'esc((d.base_tipe'):
    print(m.decode(), m in sp)
```

Any `False` on a marker the current HTML has = rebuild via `python3 scripts/sync_bengkel_app.py` (single entry point: inject + versionCode bump + cap sync + release/debug + publish).

## Data-quality probe

```python
import json, collections
j = json.load(open('data/motors.json'))
print('total', len(j), collections.Counter(d['m'] for d in j))
for f in ('img','cc','bore','stroke','kode_mesin','base_mesin','kode_rangka','th'):
    print(f, sum(1 for d in j if not d.get(f) or str(d.get(f)).strip() in ('-','')), '/', len(j))
dup = collections.Counter((d['base_tipe'], d['t'], d['th']) for d in j)
print('dupes', [k for k,v in dup.items() if v>1])
```

Expected-by-design: `img` empty for discontinued heritage (no official image exists — never backfill from unofficial hosts), `cc/bore/stroke` empty only for electrics.

## Improvement review

Rank findings, tag each **lokal (0 request)** or **butuh network**, and lead with anything that blocks a feature the user already shipped:

1. **Stale artifact** — APK older than the PWA HTML: the feature is live on web/PWA but absent from the download. Local fix, highest impact; always check this first.
2. **Offline data fills** — empty `kode_rangka`/`kode_mesin`/`base_mesin`/`th` and PNP rebuilds from `data/hc_products.json` (~22k produk), `hc_catalog_scan.json`, `nambo_index.json`, `part_pnp.json`. Local.
3. **Parser/robustness bugs** — empty yields where the dumped page length is full (parser, not WAF). Local.
4. **Serving cost** — `GET /api/spareparts` returns the whole `spareparts.json` (multi-MB) with no `compression`, no `Cache-Control`/ETag, no filter, while `/:kode` already exists; the user is on metered quota. Propose per-kode + gzip + cache headers.
5. **Auth hardening** — `/api/admin/login` has no rate limit (grep `server.js` + `package.json` for `rate-limit`/`helmet`/`compression`: absent = absent). Propose `express-rate-limit` on the login route.
6. **Version hygiene** — `versionName` lags `versionCode` (numeric code advances, user-visible name stays). Bump `versionName` with the next publish.
7. **Repo hygiene** — the server dir is not a git repo, so `data_backups/` is the only rollback; propose `git init` + initial commit and moving stray `.bak_*` out of `data/`.
8. **Scrape backlog** — report only counts (bloks, empty bloks, `{error:"waf len…"}` bloks, part rows). Do not schedule more crawling in a session where WAF is hot.
