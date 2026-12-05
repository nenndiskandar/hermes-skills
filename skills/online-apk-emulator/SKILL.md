---
name: online-apk-emulator
description: Use when an APK must be run/tested without /dev/kvm.
---

# Online APK emulator (myandroid.org)

Use when the user wants to actually run an APK and local emulation is not viable. Check first: `ls /dev/kvm` — instabox VMs have no KVM, so the local `android-sdk` emulator cannot boot an image. The online emulator at myandroid.org streams an Android desktop over Apache Guacamole in a browser tab instead; it needs no local KVM.

## Workflow

Do the whole flow in a `browser_exec` session (cookies must persist across steps).

1. **Open the file manager** — `new_tab("https://www.myandroid.org/filemanager.php?username=<anyname>")`. The username is a free-form bucket name; any string works and files are scoped to it. Wait ~8s; the page shows `Content of /` once loaded.
2. **Upload the APK**:
   - `js("document.getElementById('upload').click()")` — this creates a *dynamic* `input[type=file][name=files]` (none exists in static HTML; `querySelectorAll('input[type=file]')` is empty before the click).
   - Get its node: `cdp('DOM.getDocument')` then `cdp('DOM.querySelector', nodeId=..., selector='input[type=file][name=files]')`.
   - `cdp('DOM.setFileInputFiles', files=['/abs/path.apk'], nodeId=...)` — the only reliable way to fill it; then dispatch `new Event('change',{bubbles:true})`.
   - `js("document.getElementById('buttonUpload').click()")` and wait. Success sign: the file appears in the table with a `>Run_APK` button and a POST to `filemanager.php?service=apkonserver01&username=...` fires.
3. **Get the run URL** — clicking `>Run_APK` calls `ifm.editFile(name)`, which does `window.open("https://www.myandroid.org/run/start.php?app=android_blank&apk=" + encodeURIComponent("/var/www/html/weboffice/mydata/<username>/NewDocuments/<currentDir>/<filename>"))`. Popup blocking makes this unreliable from automation; instead capture the URL by overriding `window.open`, or construct it directly (`currentDir` is `""` at top level, so path is `.../NewDocuments//<filename>`).
4. **Arm the session**: navigate to the run/start.php URL. It 307s once (sets the `apkxx` cookie), lands on `/run/start.php`, which links to `playonline/androidemulator.php?apk=<path>` — opening *that* page sets the `apk` cookie (Max-Age 1000 s) the next step reads. Wait for `Ready!! Click Enter`, then `js("document.getElementById('talpa-splash-button').click()")`.
5. **Resolve the stream URL** (the page's own JS does this; replicate it with curl when the ENTER click misbehaves):
   - `GET https://www.myandroid.org/community/user.php?username=<name>` → returns the server, e.g. `server64`.
   - `GET https://www.myandroid.org/runapk/create-myandroid.php?mobile=no&service=<server>&username=<name>&app=&apk=<urlencoded apk path>` → returns the guest, e.g. `guest02`. **This endpoint requires a Referer header** (`-e https://www.myandroid.org/playonline/androidemulator.php`) or it errors out.
   - Stream URL: `https://stream.myandroid.org/osessionx<NN>/#/?username=guest<NN>&password=server01<NN>` where NN is the digits after `server` and after `guest` respectively. Password is `server01` + guest digits — it does NOT contain the server number.
6. **Open the stream** — `goto_url(stream_url)`. Success: URL advances to `#/client/REVGQVVMVABjAGRlZmF1bHQ=...` (title `DEFAULT`) and body shows `CONNECTING` → `Connected to UptoPlay`. Android boot + APK install then takes 1–5 min; poll the canvas/body text.

## Pitfalls (update 2026-12)

- **Guacamole stream terlalu berat untuk headless Chromium di VM kecil (4 core, no KVM)** — websocket daemon browser-harness mati (`no close frame received`) atau tab crash saat stream video jalan. Sesi emu dengan iframe stream = crash dalam ~1-2 menit.
- **create-myandroid.php via fetch dari halaman myandroid.org sering balikin HTML homepage** (bukan guestNN) — via urllib Python dengan header Referer selalu sukses. Selalu pakai urllib untuk create-myandroid.
- **Username harus cookie `username` browser** (random 10 char dari getCookie), BUKAN nama bucket file manager. Ambil via `document.cookie.match(/username=([^;]+)/)` di halaman myandroid.org.
- **myEnter()/myEnterXXX() menyebabkan top-level redirect ke homepage** setelah ~6 detik — inprogress.php iframe lalu iframe stream. Jangan navigate top ke stream URL: selalu redirect 302 ke homepage. Gunakan iframe yang di-inject manual dengan atribut `sandbox` (tanpa allow-top-navigation) agar frame-buster tidak membunuh top window.
- Formula stream URL terkonfirmasi dari `myEnterXXX.toString()`: `https://stream.myandroid.org/osessionx<numserver>/#/?username=guestNN&password=server01<numguest>`.
- **Kesimpulan praktis: emulator online ini TIDAK reliable untuk automated testing** — sesi sering overcapacity (Error-overcapacity), stream berat, session reclaimed 5 menit. Untuk QA UI iScanner, lebih baik minta user test + screenshot.

## Pitfalls (lama)

- A wrong password in the stream URL (e.g. embedding the server number) makes `stream.myandroid.org` 302 to the myandroid.org homepage with no error message — if you land on the homepage, suspect the `username`/`password` query values, not the session.
- `create-myandroid.php` returns a PHP notice instead of `guestNN` without the Referer header — always send it.
- Free sessions are reclaimed after ~5 min of inactivity; if testing pauses, expect to redo the ENTER → create-myandroid step (the uploaded APK stays in the file manager bucket).
- The file input is created only after clicking `#upload`; setting files on a non-existent input silently does nothing.
- `browser_exec` has no `click()` helper — click via `js("el.click()")` or `js("document.querySelector(...).click()")`.
