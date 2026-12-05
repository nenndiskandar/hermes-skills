---
name: openwrt-router-operations
description: Use when tuning OpenWrt router settings or tethered modems.
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [openwrt, openclash, dns, router, mihomo, modem]
    related_skills: []
---

# OpenWrt Router Operations

## When to use

Any task against the home gateway (`reyre-wrt`, `192.168.1.1`, OpenWrt 24.10.4 aarch64/armsr): client connectivity, DNS issues, OpenClash/mihomo, multi-modem tethering WAN interfaces (`usb0`/`usb1`), checking modem web panels or checking mobile package quotas via SMS/USSD/modem panels.

## Android Tethered Modem via ADB
See `references/android-tethered-modem.md` for inspecting signal, telephony state, capturing non-blank screenshots (wake + dismiss keyguard first), and recording screen operations. Multiple tethered phones appear as multiple ADB devices — always target with `adb -s <serial>`.

## OpenClash multi-modem (MODEM groups / LOAD-BALANCE)
See `references/openclash-config-multimodem.md` before touching proxy groups or provider files: the config source of truth lives in `/etc/openclash/config/`, direct edits to `/etc/openclash/universal.yaml` get overwritten on restart, provider YAMLs can be corrupted by appended LuCI HTML, and a dead MODEM group inside a round-robin LOAD-BALANCE blackholes 1/N of connections.

## Persistent kernel tuning
This router keeps tuning in `/etc/sysctl.d/99-openwrt-tuning.conf` (`net.core.default_qdisc=fq`, `netdev_max_backlog=5000`, rmem/wmem 16MB, `tcp_fastopen`). Check it before re-tuning; it is applied by the `sysctl` init service at boot.

## Installing AndroModem (Android modem mgmt app)
Official single-command installer, safe on this router (installs binary to `/opt/andromodem`, initd START=99, LuCI menu under Status → Andromodem, web UI on `:49153`):
```sh
wget -O - https://raw.githubusercontent.com/basiooo/andromodem/main/andromodem_openwrt.sh | sh -s install
```
Verify after install: `/opt/andromodem --version`, `/etc/init.d/andromodem enabled`, `pgrep -f andromodem`, and port 49153 bound. Update with `sh -s update`. ADB on the router is old (1.0.32) but AndroModem bundles its own goadb; if devices show empty, upgrade `adb` via opkg first.
