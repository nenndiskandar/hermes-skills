# IPCar Login Frame — Allwinner sdv (port 6666)

## Frame header (8 bytes, little-endian)
`[u16 magic 0xABCD][u16 length][u32 type]`

## Login request — type `0x0110`, body exactly 0x81 bytes:
- bytes `0x00..0x3F`: username (64 bytes, null-padded)
- bytes `0x40..0x7F`: password (64 bytes, null-padded)
- byte `0x80`: type byte (0)

Example minimal login (`admin`/`12345`):
```python
import socket, struct
body = bytearray(0x81)
body[0:5] = b"admin"
body[0x40:0x45] = b"12345"
body[0x80] = 0
frame = struct.pack("<HHI", 0xABCD, len(body), 0x0110) + bytes(body)
s.connect(("192.168.100.1", 6666))
s.sendall(frame)
resp = s.recv(4096)
```

## Responses (type field big-endian in reply)
- `0x0112` = LOGIN_FAIL — always returned with empty body (`abcd000000000112`) when credentials not accepted or daemon hung.
- `0x0111` = LOGIN_OK — expected on success (not yet observed from WiFi path).
- `0x3003` = CONNECT_SUCCESS/ACCEPTED (`12291`) — **observed from a prior successful session** where the router connected directly to the camera via WiFi STA without HP. After this response, camera sends keepalive frames.

## Greeting on connect
Camera sends `abcd000000000112` (LOGIN_FAIL frame) on TCP connect even before any login frame is sent. Treat as camera being ready to accept login, not as a successful auth.

## Credentials
- Login username/password hardcoded in client binary libaw_net_client.so: **`admin` / `12345`**.
- Camera UID `F3J9A9NE4E6RUH6PSFZ1` and password `12345` seen in binary references are **not** used for the IPCar login frame.
- **Prior successful path:** Router → camera directly on WiFi STA (192.168.100.1:6666) logged in with UID `F3J9A9NE4E6RUH6PSFZ1` + password `12345` and received `0x3003` — this was a direct socket connection from the router, not via HP. This path was lost when HP reconnected and took exclusive control of port 6666.

## Exclusivity
Port 6666 is single-client. Only one TCP connection at a time.

## sdv daemon hang
After many failed/disconnect/reconnect cycles, `sdv` can hang: TCP connect succeeds but no response to any request (login or START_SESSION). Only power cycle resets it. See SKILL.md troubleshooting section.
