# Session ↔ Campaign Brief Sync (Library + Detail)

## When this applies
Sessions can be created from an external campaign system (e.g. TernakKlip) or manually. Library (`GET /api/sessions`) and detail (`GET /api/sessions/:id`) must show the same campaign truth so cards, filters, search, and the detail page never drift.

## Persist the brief
In `webjs/phase1_campaign.py` write the full brief to `campaign_brief.json` in the session dir:
```python
brief_data = {
  "public_id": campaign["public_id"], "campaign_id": campaign["id"],
  "title": campaign["title"], "client_name": campaign["client_name"],
  "client_avatar_url": campaign["client_avatar_url"], "thumbnail_url": campaign["thumbnail_url"],
  "description": campaign["description"], "file_brief_url": campaign["file_brief_url"],
  "share_url": campaign["share_url"], "total_prize": campaign["total_prize"],
  "current_prize": campaign["current_prize"], "total_participants": campaign["total_participants"],
  "platform_rewards": campaign["platform_rewards"], "min_threshold": campaign["min_threshold"],
  "max_threshold": campaign["max_threshold"], "tags": campaign["tags"],
  "tags_raw": campaign["tags_raw"], "source_links": campaign["source_links"],
  "platform": campaign["platform"], "is_accumulation": ..., "is_umkm": ..., "is_special_collab": ...
}
pathlib.Path(session_dir, "campaign_brief.json").write_text(json.dumps(brief_data, ensure_ascii=False, indent=2))
```
Also include `share_url = https://app.ternakklip.com/campaign/share/<public_id>` when the API omits it.

## Merge in the server
Add one helper and use it in **both** endpoints:
```js
function readCampaignBrief(sd, data) {
  try {
    const cfp = path.join(sd, 'campaign_brief.json');
    if (fs.existsSync(cfp)) return JSON.parse(fs.readFileSync(cfp, 'utf8'));
    if (data && data.campaign) return data.campaign;
  } catch {}
  return null;
}
```
- `GET /api/sessions` (`_listSessions` / `listSessions`): for each `session_data.json` do `campaign = readCampaignBrief(sd, data)`, return `has_campaign: !!campaign` plus `campaign: {campaign_id, public_id, title, client_name, client_avatar_url, thumbnail_url, total_prize, current_prize, total_participants, platform_rewards, min_threshold, max_threshold, tags, tags_raw, source_links, platform, is_accumulation, is_umkm, is_special_collab, share_url, file_brief_url, description, created_at, updated_at}` and `clips` via `listClips`.
- `GET /api/sessions/:id`: return `{id, url, status, title, channel, created, updated, duration, total, total_highlights, clips, has_campaign, campaign, highlights, logs: {process, refind, campaign}, video_info}` where `logs` are `tailFile(..., 6000)` of `process.log`, `refind.log`, and `campaign_auto.log`.
Keep field names identical between list and detail — a renamed key breaks the frontend merge.

## Ranking and expanding source_links
In `POST /api/campaign/auto/:id` do not pick `source_links` by URL alone. Normalize each entry to `{url,label}`, drop labels matching `/poster|thumbnail|cover|image|foto|banner|sample|mockup/i` (keep `{url,label}` together), score `youtu 100 > gdrive file 90 > gdrive folder 75 > tiktok video 80 > ig/fb 70`, sort with `getRanked`, then walk ranked candidates: if `drive.google.com/drive/folders/<id>` expand PRIMARY with `python -m gdown --json <folderUrl>` (25s timeout, pref `mp4>mov>mkv`, filter poster regex) and only fallback to `yt-dlp --flat-playlist --skip-download -J <folderUrl>` (pass `--cookies cookies.txt` when exists, 18s timeout, `maxBuffer 8MiB`) on gdown failure; pick the first video-file entry whose title/ext is not image/pdf and whose label does not match the poster regex; if a GDrive file, pick directly after the label filter; log `Sources ranked N: label score | ...`, `Folder detected, expanding`, `gdown expand ... -> N entries, video M`, `Folder expanded M files -> picked <url>`, and final `Final source`. Apply the same `getRanked`/`tryExpandFolder` to the `j.campaign.source_links` fallback. Guard both file and expanded URLs with `checkTooLarge 500MB` before picking.

## Frontend contract
- `index.html` cards read `s.campaign` / `s.has_campaign` from the list, render avatar + title + client, 3-column prize/participants/rewards, source_links (first 2) + brief PDF + share copy, badge `TernakKlip`, filter `filterCampaign` (all/ternakklip/manual/accumulation), and search haystack that includes `camp.title + client_name + tags + description + platform`.
- `session.html` reads `GET /api/sessions/:id` once and renders the Campaign Sync Card (prize, rewards, tags, sources, brief, share) plus session info, highlights (virality, hook, timed_title), clips grid, and 3-tab logs. Do not add a second fetch for campaign parts — detail already contains them.

## Verification (quota-safe, no video download)
1. Create a dummy `output/sessions/tk_verify_xxx` with `session_data.json` + `campaign_brief.json`, then `curl /api/sessions` shows `has_campaign: true` and the expected counters.
2. `curl /api/sessions/<id>` returns `campaign` keys, `highlights` length, `clips` length, and `logs` keys.
3. Remove the dummy after checks; restart `autoclipper-webjs` and confirm `node --check` and `py_compile` pass and `grep —` count is 0.
