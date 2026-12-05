# OpenWRT Wi-Fi STA connection to camera AP

## Goal
Connect OpenWRT router to camera's own Wi-Fi AP so the router reaches `192.168.100.1:6666`, without letting the camera interface become the WAN.

## Standing rule (safety)
The router is the lab's internet gateway — do not let `wlan0`/`phy0-sta0` carry a default route. Set `defaultroute='0'` and `peerdns='0'` on the camera interface; keep WAN on `usb0`/`usb1`.

## Commands (run from a host with SSH key/password access to 192.168.1.1)
```bash
# Backup first
scp root@192.168.1.1:/etc/config/network /root/cfgbackup/network.bak
scp root@192.168.1.1:/etc/config/wireless /root/cfgbackup/wireless.bak

# Enable radio0, add STA interface + camera interface without default route
ssh root@192.168.1.1 " \
uci set wireless.radio0.disabled='0'; \
uci set wireless.cam_sta=wifi-iface; \
uci set wireless.cam_sta.device='radio0'; \
uci set wireless.cam_sta.mode='sta'; \
uci set wireless.cam_sta.ssid='BPRO5  AE  2S'; \
uci set wireless.cam_sta.encryption='psk2'; \
uci set wireless.cam_sta.key='1234567890'; \
uci set wireless.cam_sta.network='cam'; \
uci set wireless.cam_sta.disabled='0'; \
uci set network.cam=interface; \
uci set network.cam.proto='dhcp'; \
uci set network.cam.defaultroute='0'; \
uci set network.cam.peerdns='0'; \
uci set network.cam.metric='200'; \
uci commit wireless; uci commit network; wifi reload"

# Verify
ssh root@192.168.1.1 "iw dev phy0-sta0 link; ip -4 addr show phy0-sta0 | grep inet; ip route | grep default"
```

## Expected result
- `iw dev phy0-sta0 link` → "Connected to <camera MAC> (SSID: BPRO5  AE  2S)"
- `ip -4 addr show phy0-sta0` → `inet 192.168.100.x/24`
- Default routes remain on `usb0` (metric 1) / `usb1` (metric 2)

## Rollback
```bash
ssh root@192.168.1.1 " \
uci delete wireless.cam_sta; uci delete network.cam; \
uci set wireless.radio0.disabled='1'; \
uci commit wireless; uci commit network; wifi reload"
```
