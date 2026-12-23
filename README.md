<p align="center">
  <img src="NSS_mobile/docs/icons/icon-512.png" alt="NSS logo: a tomato shaped like a shield, with a green keyhole" width="170">
</p>
 
<h1 align="center">NSS - Nonna's Secret Sauce</h1>
 
<p align="center">
  A free, offline <b>password manager</b> with <b>two-factor login</b>, for <b>Android</b> and for <b>Windows, Linux and macOS</b>.<br>
  Your passwords stay encrypted on your own device. No server, no account, no cloud, no tracking.<br>
  Version 1.1.0 · English and Italian · <a href="CHANGELOG.md">What's new</a>
</p>
 
<p align="center">
  <b>Mobile</b> (Android): download the APK from <a href="../../releases">Releases</a>, code in <a href="NSS_mobile">NSS_mobile/</a>
  &nbsp;·&nbsp;
  <b>Desktop</b> (Windows, Linux, macOS): <a href="NSS_desktop">NSS_desktop/</a>
</p>
 
<p align="center">
  <img src="NSS_mobile/screenshots/unlock.png" alt="Android: unlock screen with the logo" width="19%">
  <img src="NSS_mobile/screenshots/home.png" alt="Android: accounts as jars filled with Italian dishes" width="19%">
  <img src="NSS_desktop/screenshots/vault.png" alt="Desktop: accounts as sauce jars on a shelf" width="58%">
</p>
 
## Contents
 
- [What NSS does](#what-nss-does)
- [Install](#install)
- [First run](#first-run)
- [Forgot your master password?](#forgot-your-master-password)
- [Automatic backup](#automatic-backup)
- [Reset NSS](#reset-nss)
- [Fingerprint or face unlock (mobile)](#fingerprint-or-face-unlock-mobile)
- [Lock when you leave the app](#lock-when-you-leave-the-app)
- [Use NSS instead of your browser's password manager](#use-nss-instead-of-your-browsers-password-manager)
- [Where is my data?](#where-is-my-data)
- [Security](#security)
- [Build it yourself](#build-it-yourself)
- [Tests](#tests)
- [Project layout](#project-layout)
- [Languages](#languages) · [Contributing](#contributing) · [License](#license)
 
## What NSS does
 
Both apps share the same encryption, the same rules and the same `vault.json` file, so you can move your vault between phone and computer with Export / Import.
 
| | Mobile | Desktop |
| --- | :---: | :---: |
| Master password + 6-digit code from Google or Microsoft Authenticator (TOTP) | ✓ | ✓ |
| 8 single-use recovery codes: log in without the Authenticator, or set a new master password if you forget it | ✓ | ✓ |
| Change the master password, make new recovery codes | ✓ | ✓ |
| Automatic backup: an encrypted copy saved to a file you choose after every change | ✓ (Android app) | ✓ |
| Reset the settings, or delete everything | ✓ | ✓ |
| Argon2id + AES-256-GCM encryption of everything, site names included | ✓ | ✓ |
| Master password of at least 10 characters; common words and names with a year (`Margherita2024!`) are refused | ✓ | ✓ |
| Accounts as sauce jars on a shelf, each filled with a dish (tomato pasta, pesto, carbonara, amatriciana, gricia, ragù, lasagna, tiramisù, panzerotto, focaccia), optionally with its own icon | ✓ | ✓ |
| Search and password generator (**Generate password**: 20 characters, letters, digits and the special characters `! @ # $ % ^ & *`) | ✓ | ✓ |
| Settings panel: security, appearance, your data | ✓ | ✓ |
| Auto-lock after 1, 5, 10, 15 or 30 minutes, with tomato sauce rising in the last 10 seconds | ✓ | ✓ |
| Clipboard cleared 30 seconds after copying | ✓ | ✓ (on Windows also kept out of Clipboard history) |
| **Lock now** in ⚙ Settings, growing delay after wrong logins | ✓ | ✓ |
| Optional lock when you leave the app (mobile) or minimize it (desktop): right away or after 30 seconds | ✓ | ✓ |
| Export / import `vault.json` | ✓ | ✓ |
| English / Italian, dark / light theme | ✓ | ✓ |
| Works offline | ✓ (no internet permission) | ✓ (no network code) |
| Fingerprint (and face, on phones with secure face hardware), with an on/off switch | ✓ (Android 9+) | – |
| Face recognition on almost any phone, with an on/off switch and a warning about its limits | ✓ (Android 10+) | – |
| Fills and saves logins in the browser, instead of Google | ✓ | – (desktop browsers need an extension) |
| Screenshots of the app blocked | ✓ | – |
| Windows program `NSS.exe` | – | ✓ |
 
## Install
 
### Mobile (Android)
 
**All you need is the APK.** The files in the `NSS_mobile/` folder are published for information and transparency, so anyone can see exactly what the app does. You don't need to download or build them.
 
1. On your phone, open this repository's **[Releases](../../releases)** page and download the `.apk` file.
2. Open the file and allow the install when Android asks ("Install unknown apps" for your browser or file manager).
3. Open **NSS** and follow [First run](#first-run).
 
An update installs over the old app and keeps your vault. **Uninstalling the app erases the vault**, so use ⚙ > **Export vault** first.
 
### Desktop (Windows, Linux, macOS)
 
You need **Python 3.10 or newer**.
 
```bash
git clone https://github.com/ddoc36/NSS.git
cd NSS/NSS_desktop
pip install -r requirements.txt
python main.py
```
 
On Linux you may also need Tk: `sudo apt install python3-tk`.
 
**A Windows program (NSS.exe).** Double-click **`build.bat`**. It installs everything and builds `dist\NSS\NSS.exe`. Zip the whole `dist\NSS` folder to share it. Windows may show a "SmartScreen" warning because the program is not signed: choose *More info > Run anyway*.
 
## First run
 
The same on phone and computer:
 
1. **Choose a master password.**
   - At least 10 characters, and not a common word or name with numbers.
   - Four or more random words work well, for example `tomato lantern bicycle orbit`.
   - If you forget it, a recovery code lets you choose a new one (see below).
2. Open your Authenticator app, add an account and **scan the QR code** (or type the key by hand).
3. Type the 6-digit code to confirm.
4. **Save the 8 recovery codes** (like `K7QM-2XRA-9PDT-W4HN`) somewhere safe and offline: printed, or written on paper. They are shown only once. Keep them as carefully as the password: a recovery code together with your vault file opens the vault.
5. **Choose where to keep the automatic backup** (Android app and desktop), or do it later from ⚙ > **Automatic backup**.
 
From then on, log in with the master password and the current code. If you lose your phone, use *I lost my Authenticator* with your password and one recovery code, then link a new app from ⚙ > **Authenticator**.
 
**Already have a vault?** On the first screen choose **I already have a vault.json (import)** and log in with that vault's master password and Authenticator.
 
## Forgot your master password?
 
1. On the login screen tap **I forgot my password**.
2. Type **one recovery code** and the **Authenticator code**. If you lost the Authenticator too, tick **I lost the Authenticator too** and type **two different recovery codes**.
3. Choose the **new master password** twice. The same rules apply: at least 10 characters, not easy to guess.
 
The recovery code you used stops working; NSS tells you how many are left. Fingerprint or face unlock keeps working.
 
**Change the password or the codes yourself:** ⚙ > **Change Master Password** (your recovery codes keep working) and ⚙ > **Recovery codes** (8 new codes; the old ones stop working at once). Both ask for the current master password.
 
**Vaults from NSS 1.0.** The 1.0 recovery codes could only replace the Authenticator code. The first time you log in with your password after updating, NSS converts the vault and shows **8 new recovery codes**: save them, the old ones no longer work. Password recovery works from then on. Fingerprint or face unlock must be turned on again once.
 
## Automatic backup
 
Every time you add, change or delete an account, NSS writes an encrypted copy of the vault (the same as `vault.json`) to a file you chose, and shows **Backup updated**.
 
- **Android app:** you choose the file with Android's "save as" window, for example in Downloads or Google Drive. NSS keeps the permission to update that one file and nothing else.
- **Desktop:** you choose the file, for example in Documents or a folder synced with OneDrive, Google Drive or Dropbox.
- Choose it at the end of the first setup, or later from ⚙ > **Automatic backup**, where you can also change it or turn it off.
- To use the backup, ⚙ > **Import vault** (or *I already have a vault.json* on a new device). It opens only with the master password or a recovery code.
 
## Reset NSS
 
In ⚙ > **Reset**:
 
- **Reset settings** puts the language, theme, auto-lock, lock when leaving, fingerprint or face unlock and automatic backup back as they were at the start. **Your vault and your passwords stay.**
- **Delete everything** erases the vault with all your passwords and every setting from this device, and NSS starts again from the first setup. It asks twice: first a confirmation, then you must type **DELETE** (in Italian **ELIMINA**). It cannot be undone. A backup file you saved elsewhere is not deleted.
 
## Fingerprint or face unlock (mobile)
 
NSS has two ways to open without the password. You can turn on one of them at a time, from ⚙ > **Security**.
 
| | **Fingerprint** | **Face recognition** |
| --- | --- | --- |
| Opens with | Your fingerprint. The face too, only on phones with secure face hardware (for example recent Pixels) | Your face, on almost any phone, or your fingerprint |
| Android version | 9 or newer | 10 or newer |
| How the vault key is protected | By a key in the phone's secure hardware that works **only right after** a strong biometric check | By a key in the phone's secure hardware that works only **while the phone's screen is unlocked**; NSS uses it after Android's face window says yes |
| A finger or face is added on the phone | NSS turns it off and asks for the password | NSS cannot notice it |
| Recommended for | Everyone who has a fingerprint sensor | People who unlock their phone with the face and accept the limits below |
 
**Turn it on**
 
1. Log in to NSS with your password and code.
2. In ⚙ > **Security**, turn on the switch of **Fingerprint** or **Face recognition**. For face recognition, NSS first explains its limits; tap **Continue**. The same switch turns it off.
3. Type your master password once more and confirm with your finger or face.
 
From then on, opening NSS shows Android's unlock window straight away. Tap **Use password** in it to log in with the password and code instead. If you leave the app while the window is open, it comes back when you return; you can also tap the logo.
 
**Why two ways?** Android sorts face readers into "strong" (Class 3, with special hardware) and "convenience" (Class 2, the normal front camera, as on many phones). Only strong biometrics can unlock a key in the phone's secure hardware. A convenience-grade face never appears in the fingerprint window. Face recognition accepts it, at the cost described in [Honest limits](#honest-limits).
 
NSS asks for the password again when:
- with the fingerprint, a fingerprint or face is **added or removed** on the phone (Android destroys the key, so a new finger or face can never open the vault);
- with face recognition, the phone's screen lock or secure key changes;
- the vault is **replaced** by an import;
- the sensor is locked after too many tries.
 
## Lock when you leave the app
 
⚙ > **Lock when I leave the app** (on the desktop: **Lock when I minimize NSS**) closes the vault when you switch to another app, go to the home screen or turn the screen off:
 
- **Only with auto-lock** (default): nothing changes, the auto-lock timer decides.
- **Right away**: NSS locks as soon as it leaves the screen.
- **After 30 seconds**: a quick look at another app keeps it open; a longer one locks it.
 
The windows that NSS opens itself (saving or choosing a backup file, Android's autofill settings, the Authenticator app) do not count.
 
## Use NSS instead of your browser's password manager
 
### Mobile: NSS fills logins in the browser
 
The names can differ slightly between phones. In NSS, ⚙ > **Autofill service** opens the right Android screen for you.
 
**1. Choose NSS in Android**
 
- **Pixel / Android 14 or newer:** Settings > **Passwords, passkeys & accounts** > **Preferred service** > **Change** > **NSS** > confirm.
- **Samsung:** Settings > **General management** > **Passwords, passkeys and autofill** > **Autofill service** (or **Preferred service**) > **NSS**.
- **Android 9 to 13:** Settings > **System** > **Languages & input** > (Advanced) > **Autofill service** > **NSS**. You can also search for "autofill" in Settings.
 
**2. Tell Chrome to use it** (Chrome 131 or newer)
 
Chrome > ⋮ > **Settings** > **Autofill services** > **Autofill using another service**, then close and reopen Chrome.
 
**3. Stop Google from offering to save as well** (optional, avoids two pop-ups)
 
Chrome > ⋮ > **Settings** > **Google Password Manager** > **Settings**, then turn off **Offer to save passwords and passkeys** and **Sign in automatically**.
 
**Other browsers.** Firefox, Edge, Brave, Samsung Internet, Opera, DuckDuckGo and Vivaldi use the Android service you chose in step 1. Turn off the browser's own "save passwords" option so only NSS asks.
 
**How filling works**
 
1. Tap the username or password field on a website. The suggestion **Fill with NSS · site.com** appears.
2. Tap it and use your fingerprint or face, if you turned one on (or type the password and code).
3. If you have one login for that site, it is filled in at once. If you have several, pick one.
 
<p align="center"><img src="NSS_mobile/screenshots/autofill.png" alt="Choosing the account for a website" width="30%"></p>
 
**Saving a new login.** When you log in with a new password, Android asks **Save to NSS?**. Tap Save, unlock NSS, then choose **SAVE** (one tap) or **EDIT FIRST**. If NSS already has that username for the site, it offers to replace the password.
 
**Websites on old accounts.** For a site to be recognised, the account needs its **website** (for example `github.com`). Accounts saved from the browser get it automatically; for older ones, add it with Edit. The website you type on the desktop app works on the phone too.
 
**Safety rules of autofill**
 
- NSS answers **only real browsers**: Chrome, Firefox, Edge, Brave, Samsung Internet, Opera, DuckDuckGo, Vivaldi and a few others. It never answers other apps, because an app could pretend to be a website. The fill screen shows which app is asking.
- It works only on **https** pages with a password field.
- The site must **match** the saved website. `accounts.github.com` matches `github.com`; `github.com.evil.net`, `evilgithub.com` and look-alike letters do not. Customer sites on shared hosting (`*.github.io`, `*.netlify.app`…) only match themselves. Filling an account from another site needs a second, explicit confirmation.
- Nothing is filled until you unlock NSS **and** pick or confirm the login. The browser never sees the rest of the vault.
- A login waiting to be saved is kept **in memory only** for 3 minutes, never on disk.
- Android 9 or newer is required, because older versions do not tell apps whether a page is https.
 
### Desktop: turn the browser's manager off and copy from NSS
 
Desktop browsers let a password manager fill in forms only through a **browser extension**, and NSS does not have one. So on a computer NSS cannot replace Google's password manager for autofill. Turn the browser's own manager off, so your passwords live only in NSS, and copy them from NSS when you log in:
 
- **Chrome:** menu ⋮ > **Passwords and autofill** > **Google Password Manager** > **Settings**. Turn off **Offer to save passwords and passkeys** and **Sign in automatically**. Shortcut: `chrome://password-manager/settings`.
- **Edge:** menu … > **Settings** > **Passwords**. Turn off **Offer to save passwords**. Shortcut: `edge://settings/passwords`.
- **Firefox:** menu ☰ > **Settings** > **Privacy & Security** > **Passwords**. Untick **Ask to save passwords**.
 
Passwords already saved in the browser stay there. Move them into NSS, then delete them from the browser.
 
## Where is my data?
 
| Version | Vault file |
| --- | --- |
| Android | Inside the app's private storage. Uninstalling erases it: turn on ⚙ > **Automatic backup**, or use ⚙ > **Export vault** |
| Desktop, Windows | `%APPDATA%\NSS\vault.json` |
| Desktop, Linux / macOS | `~/.nss/vault.json` (only you can open the folder) |
 
- **Backup:** ⚙ > **Automatic backup** keeps an encrypted copy up to date in a file you chose; ⚙ > **Export vault** saves one copy when you ask. On the desktop you can also simply copy the file.
- **Import vault** replaces the current vault. The desktop app keeps the old one as `vault.before-import.bak`.
- **Desktop only:** settings (language, theme, auto-lock, lock when minimized, the backup file) are saved next to the vault in `settings.json`, never inside it. Set the `NSS_VAULT_FILE` environment variable to keep the vault somewhere else. Coming from the old *DNM Vault*? Nothing to do: if only the old vault exists, NSS keeps using it.
 
## Security
 
| Part | What is used |
| --- | --- |
| Vault key | A random 256-bit key encrypts the vault. It is stored twice, wrapped: once by the key from your master password, once by each recovery code |
| Key from your master password | Argon2id, 64 MiB of memory, 3 passes, 4 lanes |
| Encryption | AES-256-GCM, a fresh random nonce at every save; any change to the file is detected |
| Master password | At least 10 characters; common words, names and sequences are refused |
| Second factor | TOTP, 30-second codes, a code cannot be used twice |
| Recovery codes | 8 codes of 16 random characters (about 79 bits each). Each one wraps the vault key with AES-256-GCM; using a code removes it. Wrong codes get the same growing delay as wrong logins |
| Wrong logins | Delay of 2, 4, 8 … up to 60 seconds; the same message for a wrong password or a wrong code |
| Damaged or crafted files | Refused before any heavy work; bad accounts and oversized icons are dropped |
| Clipboard | Cleared 30 s after copying and when you lock; on Windows, kept out of Clipboard history |
| Mobile: fingerprint | The vault key is encrypted by a key in the phone's secure hardware (Android Keystore). That key works only right after a strong biometric check and is destroyed if fingerprints or faces change |
| Mobile: face recognition | The vault key is encrypted by a key in the phone's secure hardware that works only while the screen is unlocked; NSS uses it after Android's face or fingerprint check |
| Mobile: autofill | Real browsers only, https only, matching website, unlock + explicit choice |
| Mobile: app | No INTERNET permission; only its own files can load; screenshots blocked; taps through other apps' overlays ignored; no cloud backup |
| Desktop: files and network | Only the encrypted vault on disk, in a private folder on Linux / macOS; no network code |
 
NSS 1.0.0 was **penetration-tested** before release, on both versions: offline cracking, tampered and poisoned vault files, image bombs, plaintext left behind and the dependencies, plus the APK's attack surface, autofill phishing, malicious apps, XSS and framing on mobile. Ten issues were found and fixed. The changes of 1.0.1 and 1.1.0 (quick face unlock, lock when leaving, the new vault format with password recovery, automatic backup, reset) were checked with new automatic tests, including tampered vaults of the new format, not with a new penetration test.
 
### Honest limits
 
- NSS has **not** had an independent professional audit. The penetration tests were a self-assessment, and the mobile one was not run on a real phone.
- A stolen `vault.json` is only as safe as your master password. The Authenticator code protects the login screen, not the file.
- Fingerprint / face unlock replaces the password **and** the code: it is as strong as your phone's lock. If you want two factors every time, leave it off.
- **Face recognition is weaker than the fingerprint.** The face check is done by Android and NSS trusts its answer, so on a rooted or seriously infected phone it could be skipped. Convenience-grade face readers can also be fooled more easily (a photo, a relative who looks like you), and NSS cannot notice when a new face is added. Use fingerprint unlock if your phone has a sensor.
- **A recovery code is as powerful as the master password.** With your vault file (or a backup copy) and one code, anyone can open the vault and set a new password. The Authenticator check during recovery protects the app, not the file. Keep the codes offline, and make new ones (⚙ > **Recovery codes**) if someone may have seen them.
- If you lose the master password **and** all the recovery codes, nobody can open the vault, not even the author.
- Backups and exports made **before** 1.1 do not contain the new recovery codes: they open only with the password you had then.
- Anyone in control of your device (for example malware) can see what you see. Keep your system clean and updated.
- There is no sync. Move `vault.json` with Export / Import.
 
## Build it yourself
 
### Mobile: the APK
 
Optional: to use NSS on your phone, the ready-made APK from the Releases page is all you need. This section is for anyone who wants to check that the official APK matches the code, as the [license](LICENSE) allows.
 
You need Linux (or WSL) and these packages:
 
```bash
sudo apt-get install -y openjdk-17-jdk-headless aapt apksigner zipalign dalvik-exchange libandroid-23-java
```
 
Autofill and biometrics need the `android.jar` of an Android SDK platform 28 or newer, only to compile (nothing from it goes into the APK):
 
```bash
cd NSS_mobile/android
COMPILE_JAR=$ANDROID_HOME/platforms/android-34/android.jar \
KEYSTORE=/path/to/your.jks KEYSTORE_PASS=... VERSION_NAME=1.1.0 VERSION_CODE=14 ./build-apk.sh
```
 
The APK is written to `NSS_mobile/android/build/NSS.apk`.
 
- `VERSION_CODE` must be higher than the one already installed. Version 1.1.0 uses 14 (1.0.1 used 13, 1.0.0 used 12).
- **Always sign with the same key** (`.jks`), or Android will refuse to update over the old app.
- Keep the key safe and never commit it.
 
**Automatic builds (GitHub Actions).** `.github/workflows/android.yml` (at the root of the repository) builds the APK when you push a tag such as `v1.0.0`, and attaches it to the release. Add two repository secrets: `ANDROID_KEYSTORE_BASE64` (your `.jks` encoded with `base64 -w0`) and `ANDROID_KEYSTORE_PASSWORD`.
 
### Desktop: NSS.exe
 
Double-click **`NSS_desktop\build.bat`** on Windows. It builds `dist\NSS\NSS.exe` with PyInstaller, using `assets\icon.ico` as the program icon. On Linux and macOS, run `python main.py` as shown in [Install](#install).
 
## Tests
 
**Mobile** (needs Node 20 or newer and nothing else):
 
```bash
cd NSS_mobile
node tests/security.mjs      # tampered and poisoned vaults, image bombs, autofill look-alike sites, weak passwords
```
 
**Desktop:**
 
```bash
cd NSS_desktop
python tests/test_vault.py                 # encryption, TOTP, recovery codes, file handling
python tests/test_security.py              # tampered and poisoned vaults, image bombs, weak passwords, file permissions
python tests/test_v11.py                   # 1.1: password recovery, recovery codes, automatic backup, reset
python tests/test_leave.py                 # lock when the window is minimized
python tests/test_gui.py                   # clicks through the real window (needs a screen)
xvfb-run -a python tests/test_gui.py       # the same, on a Linux machine without a screen
```
 
All tests use temporary data, so your own passwords are never touched.
 
## Project layout
 
```
README.md, LICENSE   this page and the license, for both versions
CHANGELOG.md          what changed in each version
.github/workflows/    automatic APK build (from NSS_mobile/android)
```
 
**NSS_mobile/**
 
```
docs/                 the app: index.html, app.js (screens), vault.js (encryption, file checks, password rules),
                      match.js (website matching), dishes.js and icons.js (drawings), sauce.js (auto-lock animation),
                      i18n.js (English / Italian), style.css. These files run only inside the Android app
android/              the Android shell: MainActivity (WebView), NssAutofillService + AutofillSupport (autofill),
                      AutofillActivity, Biometric (Keystore: fingerprint and face recognition), build-apk.sh
brand/                the logo as SVG (full, small, one colour, with the NSS lettering)
tests/security.mjs    the penetration-test attacks, as repeatable tests
screenshots/          pictures for the README
```
 
**NSS_desktop/**
 
| File | What it does |
| --- | --- |
| `main.py` | The whole window: login, setup, jar shelf, settings panel, dialogs, the cooking screen |
| `sauce_tk.py` | The sauce that rises before the auto-lock |
| `vault.py` | Encryption, opening and saving the vault (format v3, and v2 from NSS 1.0), file checks, TOTP, recovery codes and password recovery, master-password rules. No GUI code |
| `i18n.py` | All texts in English and Italian, and the language choice |
| `settings.py` | Small settings (language, theme, auto-lock, lock when minimized) saved next to the vault |
| `eggs_tk.py` | Small extras of the interface |
| `assets/` | App icon, logo, the dishes for the jars (`dishes/`) and the settings icons (`icons/`), drawn the same as in the Android app |
| `brand/` | The logo as SVG (full, small, one colour, with the NSS lettering) |
| `tests/` | `test_vault.py`, `test_security.py`, `test_v11.py`, `test_leave.py`, `test_gui.py` |
| `build.bat` | One-click Windows build with PyInstaller |
| `screenshots/` | Pictures for the README |
| `requirements.txt` | The Python packages NSS needs |
 
## Languages
 
NSS starts in your system language (English or Italian). Change it any time from ⚙ > **Language**; the choice is remembered. On the desktop, set `NSS_LANG=en` or `NSS_LANG=it` to force a language for one run.
 
## Contributing
 
Bug reports and ideas are welcome: open an issue and say whether you use the mobile or the desktop version. **Security problems:** don't open a public issue. Report them privately from the repository's **Security** tab > **Report a vulnerability**, with what an attacker can do, the steps and your version, phone or operating system. The code is published so you can check what NSS does; changes to it are made only by the author, so please suggest them in an issue rather than a pull request.
 
**Never post your `vault.json`** in an issue.
 
## License
 
NSS is **source-available, not open source**. You may download and use the official app for free and read all of its code, but you may not modify it, redistribute it or sell it. The full terms are in [LICENSE](LICENSE).
 
The third-party code in `NSS_mobile/docs/vendor/` (hash-wasm and the QR code generator) keeps its own MIT license.
 
