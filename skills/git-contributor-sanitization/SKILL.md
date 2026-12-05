---
name: git-contributor-sanitization
description: Use when sanitizing git repo to a single contributor.
version: 1.0.0
author: Hermes Agent
license: MIT
---

# Git Contributor Sanitization

Make GitHub show exactly one contributor. Local `shortlog` fixes do not affect GitHub.

## Preflight

- Enumerate every alias before touching history:
  `git log --all --format='%an <%ae>' | sort | uniq -c | sort -rn`
- Enumerate message trailers that also create contributors:
  `git log --all --format='%B' | grep -ic "Co-Authored"` — any non-zero creates a contributor even when author is clean.
- Missing alias or trailer stays as a separate contributor after rewrite.

## Procedure

1. **Map aliases locally with `.mailmap`** (fast local display fix, required for `shortlog`):
   ```bash
   cat > .mailmap <<'EOF'
   USER <USER-EMAIL> jipraks <ajiprakoso1995@gmail.com>
   USER <USER-EMAIL> USER <USER@users.noreply.github.com>
   USER <USER-EMAIL> root <root@clipper.enjangkurniawan>
   # add every alias from preflight
   EOF
   git check-mailmap "jipraks <ajiprakoso1995@gmail.com>"  # -> USER <USER-EMAIL>
   git add .mailmap && git commit -m "chore: .mailmap satukan semua contributor ke USER <USER-EMAIL>"
   ```

2. **Rewrite all history — author/committer + message trailers**:
   ```bash
   rm -rf .git/refs/original/
   FILTER_BRANCH_SQUELCH_WARNING=1 git filter-branch -f --env-filter '
   export GIT_AUTHOR_NAME="USER"
   export GIT_AUTHOR_EMAIL="USER-EMAIL"
   export GIT_COMMITTER_NAME="USER"
   export GIT_COMMITTER_EMAIL="USER-EMAIL"
   ' --msg-filter 'sed -e "/^Co-Authored-By:/Id" -e "/^Co-authored-by:/Id"' --tag-name-filter cat -- --all
   rm -rf .git/refs/original/
   git reflog expire --expire=now --all && git gc --prune=now --aggressive
   ```

3. **Verify before pushing** (check both HEAD and --all, gc removes dup counts):
   ```bash
   git log --format='%an <%ae>' | sort | uniq -c | sort -rn  # must be 1 line (HEAD)
   git log --all --format='%an <%ae>' | sort | uniq -c | sort -rn  # must be 1 line (--all)
   git shortlog -sne --all                                   # must be 1 line
   git log --all --format='%B' | grep -ic "Co-Authored"     # must be 0
   git rev-list --all --count                                # should equal HEAD count after gc
   ```

4. **Force-publish** (rewrites remote hashes — collaborators must reclone):
   ```bash
   TOKEN=$(tr -d ' \n\r' < PATH-TO-GITHUB-PAT)
   git remote set-url origin "https://${TOKEN}@github.com/<owner>/<repo>.git"
   git push --force origin <branch>
   git remote set-url origin "https://github.com/<owner>/<repo>.git"
   git fetch --all
   ```

5. **Verify on GitHub** (API is truth; page HTML cache lags 15m-6h):
   ```bash
   # anon=1 is required — anon=0 returns [] when email is private/Anonymous
   curl -s -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" \
     "https://api.github.com/repos/<owner>/<repo>/contributors?per_page=100&anon=1"
   # should return 1 entry -> USER <USER-EMAIL> 148
   curl -s -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" \
     https://api.github.com/repos/<owner>/<repo>/commits?per_page=3  # author must be USER
   # HTML currentOid/commitCount updates immediately; sidebar Contributors does not
   curl -s -A "Mozilla/5.0" https://github.com/<owner>/<repo> | grep -o '"currentOid":"[^"]*"'  # new HEAD
   curl -s -A "Mozilla/5.0" https://github.com/<owner>/<repo> | grep -qi "jipraks\|claude" && echo "still cached" || echo "HTML clean"
   ```

## Pitfalls

- `shortlog` respects `.mailmap` locally but GitHub's Contributors graph does not — do not stop at `.mailmap`, complete filter-branch + force push.
- Always include `--msg-filter 'sed -e "/^Co-Authored-By:/Id"'` — GitHub parses `Co-Authored-By:` trailers into a contributor even when author/committer are already sanitized, so env-filter alone leaves `claude` in the graph.
- Check all refs with `git log --all`, not just `HEAD` — trailers may live on older refs.
- PAT must be read from `PATH-TO-GITHUB-PAT` (chmod 600) via `tr -d < file`, never plaintext in chat, logs, or memory entries.
- After `git filter-branch`, local and remote diverge on every commit — use `--force`, never merge or pull.
- Multi-branch repos need every branch pushed (`main`, `master`, etc.) — each branch is a separate ref with its own history.
- GitHub Contributors API without `anon=1` returns `[]` for private/Anonymous emails — always verify with `anon=1`; screenshot/page HTML alone is not truth.
- After `filter-branch`, `git rev-list --all --count` may double until `rm -rf .git/refs/original/ && git gc --prune=now` — verify counts only after gc.
- HTML `currentOid`/`commitCount` reflect the new HEAD immediately, but the Contributors sidebar is a batch `stats/contributors` job — expect `Contributors 4` for hours after a correct push; trust the API, not the screenshot.
