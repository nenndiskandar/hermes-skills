# Where To Get OpenWrt Firmware

Use when the user asks for firmware images, a build with a feature preinstalled (voucher,
hotspot, daloRADIUS), or an upgrade for an STB-class box such as the Amlogic B860H.

## Decision first: reflash or not

Check the running system before recommending a download (`cat /etc/openwrt_release`, `opkg list-installed`).
If the installed firmware is a current stable branch with the needed packages available,
adding packages on the live system is faster and reversible; a reflash wipes config and
resets the SSH path. Recommend a prebuilt image only when the user explicitly wants a
bundle (e.g. daloRADIUS + CoovaChilli + PHP preinstalled), and say plainly what branch it
pins and that it costs a config wipe.

## Official sources

- Firmware selector (device-aware, allows custom package lists): https://firmware-selector.openwrt.org/
- Release tree: https://downloads.openwrt.org/releases/
- Release notes / changelog per version: https://github.com/openwrt/openwrt/releases
- Table of Hardware with download links: https://openwrt.org/toh/views/toh_fwdownload

Verify downloads against the published signature/hash for the target — a corrupt image on
an STB means USB-recovery work, not a simple retry.

## Amlogic / Rockchip / Allwinner STB boxes

These boards are not in the official target tree under their consumer model name; they are
built by the community packaging the armvirt rootfs with an Amlogic kernel.

- https://github.com/ophub/amlogic-s9xxx-openwrt/releases — images named
  `openwrt_<variant>_amlogic_<soc>_k<kernel>_<date>.img.gz`
- https://github.com/v1nch3r/amlogic-openwrt — fork carrying the device support table
- Firmware names by SoC: `s905x3` (X96-Max+, HK1-Box), `s905x2` (X96Max), `s905x` (HG680P,
  **B860H**), `s905w`, `s905d` (N1), `s912`, `s922x`

Install onto the box: write the `.img.gz` to USB with Rufus/balenaEtcher, boot the box from
USB, then in the booted OpenWrt go to **System → Amlogic Service → Install OpenWrt** and pick
the eMMC install action. The same LuCI page does online/manual firmware updates afterwards.

## Voucher / hotspot bundles

Prebuilt community images for B860H-class boxes exist that ship daloRADIUS, CoovaChilli,
PHP and MariaDB with voucher/member/trial login roles. They pin an older OpenWrt branch and
carry a vendor default root password — treat both as migration work, not a drop-in.
Prefer `opennds` or `pirania` on the current firmware (see
`references/guest-network-isolation.md`); reflash only on explicit request.
