# Sparepart Catalog Sources — Honda (BengkelKu)

Decision table for filling `motors.json` sparepart/PNP + fallback PDF. All hosts are official dealer catalogs, not generic image search.

| Source | URL pattern | Per-blok E/F viewer? | WAF / throttle | Coverage | Direct PDF | Use for |
|---|---|---|---|---|---|---|
| **hondacengkareng.com** | `/catalogs/katalog-suku-cadang-honda-<slug>/` + `/e10-c-g-starter-...` + `/produk/<kode>/` | ✅ `Gambar \| Nama \| Kode \| Harga` + product `Produk ini bisa digunakan oleh motor:` | `403 ki-edge` on `curl`, `429` after ~3 req — use `web_extract` only; pilot 1 req/3–4s + jitter + 6–14s cooldown max 3 parts/blok, **mass A-Z 1.5s gap + parallel 5 `web_extract` chunks + 0.8s inter-chunk** | Per-type, Daftar Isi per motor 20–77 links; relevant E + F after filtering `mark/stripe/emblem/decal` → ~20–33 blok/motor; key normalized via `^[ef][\-\d]+` stripped to `e10/f40`; `len<600` = WAF store `{error}` | via viewer not PDF | **Primary for PNP cross-motor** — only source that gives `kode → {ukuran, PNP[]}` truth |
| **nambomotor.com** | `/halaman/detail/katalog-suku-cadang-motor-honda` → `/katalog/MATIC/BEAT K1AL (K1AL) JUNI 2024-SEKARANG.pdf` | ❌ table only `Download \| Lihat Online` text | None — `HEAD 200 application/pdf cf-cache HIT` even without delay | **105 motors** — Bebek 25 + Matic 47 + Sport 33, WIN GF6 1984 → Stylo K3V/EM1 GJK/ADV150 K0W/ADV160 K0WL/PCX160 K1ZV all present | `https://nambomotor.com/katalog/MATIC/...pdf` | **Anti-WAF fallback PDF for all 149 motors** — map `base_tipe → pdfUrl + th + noMesin/noRangka`, button `Download PDF` in Sparepart tab while blok scrape pending |
| **suma-honda.com** | `/catalog/katalog-suku-cadang-honda-beat-k1al-.../shroud-fan-cover-...` | ✅ `ItemList` ld+json `sku/price` + `FILE PART NUMBER` but Next.js SSR — requires `RSC:1` + `Next-Router-State-Tree` header, plain `web_extract` returns 0–274 chars | Next.js SSR chunked — `112k HTML` with `self.__next_f` escaped JSON, RSC fetch needed for blocks beyond page 1 (`total_page 5, per_page 12`) | Limited — 4 catalog paths detected (`K1AL/K61/KVY/CB K15/Vario K59J`), ADV150 missing | `admin.suma-honda.com/upload/pdf/catalog/beat/Katalog-Suku-Cadang-Honda-BeAT-K1AL.pdf` | **HET pricing supplement for modern BeAT/Vario/CB** only — extract `initialData → data[] {blockId, blockName, blockCover}` + per-blok `ItemListElement {sku, name, offers.price}` |
| **hondamandala.com** | `/katalog-suku-cadang-motor-honda` | ❌ table only | `cf DYNAMIC` html 3k truncated | Cub 8 + Matic ~21 + EV 3 (partial scrape) | `Lihat Online »` has no direct href | Reference only — validates `base_tipe` grouping pattern |
| **kliknss.co.id** | `/artikel/katalog-sparepart-honda-mulai-dari-astrea-hingga-pcx-160` | ❌ article table `katalog 90s → PCX160` | none | Educational | via article links | Validates PNP rule: `kode motor sama → part PNP` (e.g. BeAT eSP K81 2016–2019), not `bore×stroke` heuristic |

## Local dumps — offline first

Check these BEFORE scheduling any crawl. Everything below is a local file in `data/`; using it costs 0 requests, hits no WAF and spends no metered quota.

| Dump | Shape | Closes |
|---|---|---|
| `hc_products.json` | `kode → {name, harga, permalink, cats[]}` (~22k produk, incl. accessories) | `kode_mesin`/`base_mesin`/`kode_rangka`/`th` gaps; part name + price; PNP rebuild (match the `kode` token inside product text/permalink) |
| `hc_catalog_scan.json` | per-motor catalog slugs + recognized blok keys | which motors still have no blok mapping |
| `nambo_index.json` | `base_tipe → {pdfUrl, th, noMesin, noRangka}` | fallback PDF button, engine/frame numbers for heritage codes |
| `part_pnp.json` | `produk-url → {nama, pnp[], raw[], len}` | which product pages were parsed vs blocked |
| `spareparts.json` | `base_tipe → {nama, tahun, catalog, blok{kode → {area, url, parts[]}}}` | already-scraped blok parts; re-parse locally instead of re-fetching |

Rule: live crawl only for what the dumps cannot supply (per-blok parts tables and PNP lists the dumps lack). If a needed field is derivable from a dump, derive it offline and never send the request.

## Extraction notes

- **Yield diagnosis before blaming the WAF**: a blocked page is stored as `{error:"waf len X"}`; a page that downloaded fine but did not match the parse pattern is stored as `parts: []` / `pnp: []`. Near-zero yield with full-length `len` = parser bug — fix the regex/parse chain, because re-crawling the same pages returns the same nothing.
- **nambomotor**: single page `444k HTML` contains the full 105-row table inside `<meta description>` escaped HTML — parse with `grep` on file dump, not row regex on live DOM; `Lihat Online` is text not link so no per-blok crawl.
- **suma-honda**: `curl` without `RSC:1` gives shell `11k`; RSC chunk gives 58-block `initialData` in escaped `self.__next_f.push([1,"..."])` — decode with `RSC:1` header + `Next-Router-State-Tree` JSON array; per-blok `ItemListElement` holds `sku/name/price`.
- **hondacengkareng**: never use `curl -sL` (403), always `web_extract`; product PNP is the only valid persamaan source — `Produk ini bisa digunakan oleh motor:` string → parse `([A-Za-z0-9 ]+) ([A-Z0-9]{3,4}) \(`.
- Adaptive throttle rule: fast parallel 4–6 for `imagewebsite.astra-honda.com` (200 OK), slow 1/3–4s + jitter for `hondacengkareng.com/catalogs/*` (ki-edge WAF). Nambomotor PDF is WAF-free, no throttle needed.
- When a run trips WAF (`403`/`429`, `len<600`), stop the crawl for the whole session: confirm nothing is still in flight (`ps -eo pid,etime,cmd | grep -Ei 'scrape|hc_'`), report counts achieved so far, and continue only with the offline work above.
