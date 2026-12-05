---
name: camera-ipcar-protocol
description: Use when connecting to Allwinner IPCar cameras on port 6666.
---

# Camera IPCar Protocol Operations

## When to use

Connecting to Allwinner IPCar action cameras (e.g. B-Pro 5) via IPCar TCP protocol on port 6666: login, session management, and router WiFi STA bridge setup.

## IPCar wire format (always-on)

Every frame is 8-byte header + body, little-endian:

- `[u16 magic = 0xABCD][u16 body_len][u32 type][body...]`
- Login request: type `0x0110`, body 0x81 bytes → `[uid (64B, NUL-padded)][pwd (64B, NUL-padded)][1 byte type at 0x80]`
- Login success: type `0x0111` (LOGIN_OK) or `0x3003` (CONNECT_SUCCESS)
- Login fail: type `0x0112` (LOGIN_FAIL)
- START_SESSION: type `0x0100`, empty body

Example Python frame:
```python
import struct
body = bytearray(0x81)
body[0:len(uid)] = uid
body[0x40:0x40+len(pwd)] = pwd
body[0x80] = 0
frame = struct.pack('<HHI', 0xABCD, len(body), 0x0110) + bytes(body)
```

## Procedure: login via direct TCP

1. Verify camera IP is reachable: `ping -c 2 <CAM_IP>`
2. Verify port 6666 is open: `timeout 3 nc <CAM_IP> 6666 </dev/null` → expect `abcd000000000112` (camera ACKs with LOGIN_FAIL if no session, but port is live)
3. Send `START_SESSION` type `0x0100` → expect response `0x0111` or body with session token
4. Send `LOGIN` type `0x0110` with uid/pwd body → expect `0x0111` or `0x3003`
5. If login fails with `0x0112`, the camera daemon `sdv` is in lockout — power cycle the camera (cabut daya 15 detik, colok, tunggu 45 detik)

## Procedure: router WiFi STA bridge to camera AP

The camera runs its own WiFi AP. Router connects via its internal WiFi radio (`radio0`):

1. `uci set wireless.wifinet0.ssid='<CAM_SSID>'`
2. `uci set wireless.wifinet0.encryption='psk2'`
3. `uci set wireless.wifinet0.key='<CAM_PSK>'`
4. `uci set wireless.wifinet0.network='cam'`
5. `uci set wireless.wifinet0.mode='sta'`
6. `uci set wireless.wifinet0.disabled='0'`
7. `uci set wireless.wifinet0.disabled='0'`
8. `uci commit wireless`
9. `wifi reload`
10. `ip addr show phy0-sta0` → expect `192.168.100.1xx/24`
11. `ip route add <CAM_SUBNET>/24 dev phy0-sta0 metric 50` — required so router's default gateway doesn't steal packets to camera subnet
10. `ping -c 2 <CAM_IP>` → expect reply

## Pitfalls

- **Single-client lockout:** Port 6666 accepts exactly 1 active TCP connection. If the phone app (Brica) is connected, the router gets `0x0112` or `Connection reset`. Disconnect the phone first.
- **sdv daemon hang:** Repeated failed connections can hang the camera's `sdv` daemon. Port stays open but all requests timeout. Only fix: power cycle the camera.
- **Camera WiFi AP subnet isolation:** Camera AP (192.168.100.0/24) is isolated from router's default gateway (e.g., 192.168.42.129 via usb0). After phy0-sta0 connects, add static route: `ip route add 192.168.100.0/24 dev phy0-sta0 metric 50`. Without this, ping to camera IP (192.168.100.1) fails even though interface shows connected.
- **phy0-sta0 IP loss:** WiFi interface may lose its IP (DHCP expired or AP changed). Reassign: `ifconfig phy0-sta0 192.168.100.2 netmask 255.255.255.0 up`.
- **Camera IP mismatch:** `192.168.42.1` is default in PC guide; camera dynamically uses `192.168.100.1` in AP mode. Verify via `iw dev phy0-sta0 link` + `ip addr show phy0-sta0`.
- **Camera WiFi AP steals the router's connection:** When the phone connects to the camera AP, the router's `phy0-sta0` is kicked off. Reconnect with `iw dev phy0-sta0 link` check before retrying.
- **Router cannot reach 192.168.100.0/24 gateway:** If `ping <CAM_IP>` returns 100% loss even though `ip route show` lists `phy0-sta0`, the camera AP's gateway is unreachable — the router may be associated but not authenticated on the camera's AP. Check `iw dev phy0-sta0 link` for `Connected to <BSSID>`.
- **Camera daemon `sdv` wake-up required:** Camera IPCar daemon (`sdv` on port 6666) only starts accepting connections after a client (e.g., Brica app on phone) connects and authenticates. Until then, all ports (6666, 80, 554) timeout even though ping/DNS (53) works. Workaround: either power cycle camera + immediate login probe, or use phone app once to wake daemon, then disconnect phone and use router.
- **phy0-sta0 mode DORMANT after camera reboot:** After camera power cycle, `ip link show phy0-sta0` shows `mode DORMANT` and IP may be lost. Reassign static IP: `ifconfig phy0-sta0 192.168.100.2/24 up` then re-add static route.
- **Camera default IP is 192.168.42.1** (per B-Pro 5 PC guide), but observed in-session as `192.168.100.1`. Do not hardcode; discover via `iw dev phy0-sta0 link` + `ip addr show phy0-sta0`.
- **WiFi not controllable via ADB on some phones:** `wpa_cli`/`wpa_supplicant` may be absent. Do not attempt to force phone WiFi via ADB; have the user toggle WiFi manually.

## Commands reference

```bash
# Router: connect to camera AP
sshpass -p <pw> ssh root@192.168.1.1 -p 22
  uci set wireless.wifinet0.ssid='<CAM_SSID>'
  uci set wireless.wifinet0.encryption='psk2'
  uci set wireless.wifinet0.key='<CAM_PSK>'
  uci set wireless.wifinet0.network='cam'
  uci set wireless.wifinet0.mode='sta'
  uci set wireless.wifinet0.disabled='0'
  uci commit wireless
  wifi reload

# Verify
  ip addr show phy0-sta0
  ping -c 2 <CAM_IP>

# Python login probe (run on router)
python3 -c "
import socket, struct
s = socket.socket(); s.settimeout(5)
s.connect(('192.168.100.1', 6666))
body = bytearray(0x81); body[0:5]=b'admin'; body[0x40:0x45]=b'12345'; body[0x80]=0
s.sendall(struct.pack('<HHI', 0xABCD, len(body), 0x0110) + bytes(body))
print(s.recv(4096).hex())
s.close()
"

# Phone: launch Brica via ADB
adb -s <SERIAL> shell 'am start -n com.dawnwin.brica/com.select.LogoSplashActivity'
```

## References

- `references/ipcar-protocol-format.md` — decoded IPCar frame layout, type IDs, and body offsets from `libaw_net_client.so` disassembly
- `references/b-pro-5-network.md` — observed camera IPs, subnet behavior, and gateway notes from B-Pro 5 units
- `references/b-pro-5-apk-variants.md` — APK comparison (legacy 28.6 MB vs current 67.5 MB), download links, and recommended workflows
- `references/openwrt-camera-bridge.md` — router WiFi STA-to-camera-AP recipe with uci/wifi reload sequence
- `references/single-client-pitfall.md` — single-client lockout detection and recovery steps