# Tailscale remote shell for this host (CGNAT, no inbound ports)

Goal: terminal/SSH to the server from a phone on mobile data, without exposing
port 22. Tailscale is the path that needs no extra client binary on Android
(the app IS the tunnel); `cloudflared access ssh` needs cloudflared in Termux.

## Install + login (once)

```bash
curl -fsSL https://tailscale.com/install.sh | sh
tailscale up --ssh --hostname=USER-server --accept-dns=false
```

`tailscale up` prints an auth URL and BLOCKS until the node is authorized.
Run it as a tracked background process and leave it running.

## The auth-link trap (cost the most time)

Every failed/restarted `tailscale up` regenerates the node key, so the
previously handed-out URL dies and a NEW one is printed. Symptoms of doing it
wrong: user says "sudah approve" but `tailscale status` still reports
`NeedsLogin`, and the journal shows a different `AuthURL is https://login...`
than the one the user opened.

Rules:
- Hand the user exactly ONE link from the currently running process and do not
  restart/retry while they are approving. Restart only after they report failure.
- Give the click path explicitly: open link → login → press **Connect device**
  (logging in alone does not authorize the node).
- Verify server-side, never by the user's word:
  ```bash
  tailscale status | head -3                  # must show the node + 100.x IP
tailscale ip -4
journalctl -u tailscaled -n 20 | grep -iE 'machineAuthorized|Running'
  ```
  `machineAuthorized=true` / `Switching ipn state Starting -> Running` = done.

## After it works

- Node identity: `USER-server` → `IP-TAILSCALE`, tailnet `EMAIL-TAILNET`,
  DNS `USER-server.tail3364a1.ts.net`.
- Android: Tailscale app connected → Termius host `IP-TAILSCALE` port 22, user
  `root`, password auth (sshd still allows it; over the tailnet this is encrypted).
  Then run `htui`.
- Auto-boot is real, but prove it instead of reading `is-enabled`:
  `systemctl restart tailscaled; sleep 10; tailscale status` — the node must return
  `Running` with the SAME 100.x IP and no `tailscale up`. Prefs live in
  `/var/lib/tailscale/tailscaled.state`.
- Only `tailscale down` or `systemctl disable tailscaled` kills it; recovery is
  `tailscale up --ssh` without re-login.

## Mobile TUI wrapper

`/usr/local/bin/htui` = `tmux new-session -A -s hermes "TERM=xterm-256color hermes --tui"`.

- Plain `hermes` on a phone dies with the SSH socket; inside tmux the session
  survives and `htui` re-attaches.
- Detach `Ctrl+B` then `D`; reattach `htui` or `tmux attach -t hermes`; scroll mode
  `Ctrl+B` `[`.
- Two phones attaching to the same session share one prompt — useful for
  watching, dangerous for typing. Second parallel session: `tmux new -s kerja2 "hermes --tui"`.

## Prove exposure before warning about it

A "this is exposed, we must harden it" warning on a host that turns out to be NAT-only
reads as paranoia and gets answered with "takut amat". Establish the facts first, in this order:

1. Is the claimed public IP this machine at all? Compare identity, not just reachability:
   `ssh -V` + `cat /etc/debian_version` locally vs the banner from the candidate IP
   (`timeout 5 bash -c 'exec 3<>/dev/tcp/<ip>/22; head -c 40 <&3'`). A hairpin connect can succeed
   through the router's own DNAT and fool you into thinking the host is the one answering.
   `curl -s https://internetdb.shodan.io/<ip>` (free, no key) returns `ports`/`cpe`/`hostnames`
   seen from outside — a Debian 11 / nginx hostname there is not this Debian 12 box.
2. Then measure actual attack traffic instead of assuming it:
   `journalctl -u ssh --since '30 days ago' | grep -c 'Failed password'` plus the top source IPs.
   Three failures, all RFC1918, means the only realistic attacker is someone on the LAN or tailnet.
3. Report the numbers and let the user decide. Offer hardening (key-only auth, fail2ban) as optional;
   do not spend a turn selling it, and never re-raise it after they say it is fine.

## Don't re-derive whether the host is public

The answer is always no: `192.168.1.111` behind OpenWrt, WAN on CGNAT. See the
parent SKILL.md for the banner/Shodan checks that prove an egress IP belongs to
someone else before promising the user public SSH.
