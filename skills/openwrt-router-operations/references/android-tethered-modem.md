# Android USB Tethered Modem Operations via ADB on OpenWrt

When an Android phone is connected to OpenWrt via USB tethering and ADB is available on the gateway:

## Waking Screen & Screenshots
Always wake and dismiss the keyguard before running `screencap`, otherwise the captured image will be blank (white screen):
```bash
adb shell input keyevent 26          # Wake up
sleep 1
adb shell input keyevent 82          # Dismiss keyguard / lockscreen
sleep 1
adb shell screencap -p /sdcard/modem_ss.png
adb pull /sdcard/modem_ss.png /tmp/modem_ss.png
```

## Telephony & Signal Inspection
```bash
adb shell dumpsys telephony.registry | grep -E "mState|mSignalStrength|mServiceState"
adb shell getprop gsm.operator.alpha
```

## Multiple ADB devices
Two tethered phones appear as two devices; bare `adb shell` then fails with `error: more than one device and emulator`. Always target explicitly:
```bash
adb devices                # list serials (e.g. 54cc688c, 717e070a0405, or 10.193.238.38:5555)
adb -s <serial> shell ...
```
A phone can also be reachable over IP: `adb connect <phone-lan-ip>:5555`.

## Recording Screen / Recent Apps
`screencap`/`screenrecord` on a phone whose screen is off or keyguard-locked produces a blank/white image or a ~4KB empty video (encoders abort on a locked surface). Wake + dismiss keyguard first, then record.

Backgrounding `screenrecord` (`adb shell "screenrecord ... &"`, `nohup ... &`) also yields a 4KB empty file — the encoder dies when its controlling shell exits. Run `screenrecord` in the FOREGROUND while the input events run in a background subshell on the same SSH call:
```sh
adb shell rm -f /sdcard/recent.mp4
(sleep 1; adb shell input keyevent 187; sleep 1; adb shell input swipe 360 1200 360 400 200) &
adb shell screenrecord --time-limit 5 /sdcard/recent.mp4
adb pull /sdcard/recent.mp4 /tmp/recent.mp4
```
A real recording is ~90KB+ for a few seconds; ~4KB means the screen was off/locked or the recorder was backgrounded.

## Going to the actual launcher
`input keyevent 3` (HOME) does not always leave a foreground settings/recents activity. To force the real home screen, start the HOME intent:
```sh
adb -s <serial> shell am start -a android.intent.action.MAIN -c android.intent.category.HOME
```
Confirm vs. what is actually on screen with `dumpsys window | grep mCurrentFocus` before screenshotting.
