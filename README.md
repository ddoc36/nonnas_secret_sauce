<p align="center">
  <img src="NSS_mobile/docs/icons/icon-512.png" alt="NSS logo: a tomato shaped like a shield, with a green keyhole" width="140">
</p>
<h1 align="center">NSS, Nonna's Secret Sauce</h1>
<p align="center">
  <b>The password manager that remembers, so you don't have to.</b><br>
  Free, offline, for Android, Windows, macOS and Linux. In English and Italian.
</p>
<p align="center">
  <b>Android: <a href="../../releases/latest/download/NSS.apk">download the APK</a></b>, or choose a version in <a href="../../releases">Releases</a>. The code is in <a href="NSS_mobile">NSS_mobile/</a><br>
  <b>Windows, macOS, Linux:</b> <a href="#install">make the program from the code</a> in <a href="NSS_desktop">NSS_desktop/</a>
</p>
<p align="center">
  <a href="#install">Install</a> &middot; <a href="#first-start">First start</a> &middot; <a href="#every-day">Every day</a> &middot; <a href="#how-it-protects-you">Security</a>
</p>

https://github.com/user-attachments/assets/85d37145-9a27-4d4d-b773-deb699d29460

<p align="center"><sub>NSS in 70 seconds. If the video does not play here, <a href="media/NSS_spot.mp4">open the file</a>.</sub></p>

In NSS every account is a jar on Nonna's shelf: tap it, and you are in.

- **It fills in your logins** in the browser of your phone and of your computer.
- **It saves the new ones.** Log in somewhere new and it asks: **Save** or **Don't save**.
- **It makes strong passwords**, twenty random characters in one tap.
- **It stays with you.** No account, no cloud, no subscription, no tracking.
- **It has a way back in.** Recovery codes let you choose a new master password, and an encrypted backup can follow every change.

<p align="center">
  <img src="NSS_mobile/screenshots/unlock.png" alt="Android: the unlock screen" width="19%">
  <img src="NSS_mobile/screenshots/home.png" alt="Android: accounts as jars filled with Italian dishes" width="19%">
  <img src="NSS_desktop/screenshots/vault.png" alt="Desktop: accounts as sauce jars on a shelf" width="58%">
</p>

## Install

| You have | Do this |
| --- | --- |
| Android | Download **`NSS.apk`** from [Releases](../../releases/latest) |
| Windows | Make the program from this code: [double-click one file](#windows) |
| Linux | Make the program from this code: [run one script](#linux) |
| macOS | [Start NSS with Python](#macos) |

The code is all here: `NSS_mobile` is the phone app, `NSS_desktop` the computer app.

### Android

Android 7 or newer. Filling in logins needs Android 9.

1. On your phone, open **[Releases](../../releases/latest)** and download **`NSS.apk`**.
2. Open the file and allow the install when Android asks.
3. Open **NSS** and follow [First start](#first-start).

**To let NSS fill in your logins:** in NSS open **⚙ > Autofill service** and choose NSS. If you use Chrome, also open Chrome's **Settings > Autofill services**, choose **Autofill using another service** and restart Chrome.

### Windows

1. Install [Python 3.10 or newer](https://www.python.org/downloads/) and tick **Add python.exe to PATH** during its setup.
2. At the top of this page press **Code > Download ZIP**, then unzip the file.
3. Open the `NSS_desktop` folder and double-click **`build.bat`**. It needs the internet and takes a few minutes.
4. It asks **where to save the program**. Write a folder, for example `C:\Programs`, or press Enter to use `NSS_desktop\dist`. It can be anywhere, also outside the folder you downloaded.
5. Open **`NSS.exe`** in the `NSS` folder it made there.

### Linux

1. Install what NSS needs. On Ubuntu and Debian:

```bash
sudo apt install python3-tk python3-venv python3-dev binutils
```

2. Press **Code > Download ZIP** at the top of this page and unzip the file.
3. Open a terminal in the `NSS_desktop` folder and run:

```bash
bash build.sh
```

4. It asks **where to save the program**. Write a folder, for example `~/apps`, or press Enter to use `NSS_desktop/dist`.
5. Open **`NSS`** in the `NSS` folder it made there.

**On Windows and Linux** keep the whole `NSS` folder together: the program does not work alone. You can move the folder later, and once the program works you can delete the code. Your vault is [somewhere else](#technical-details), so it is not touched. If you use the browser extension, load it again from the new place.

### macOS

Install Python 3.10 or newer, download and unzip NSS as above, then open a terminal in the `NSS_desktop` folder and run:

```bash
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
python main.py
```

The next times, only `. venv/bin/activate` and `python main.py` are needed. This way works on Linux too.

### Chrome, Edge and Brave on the computer

In the desktop app open **⚙ > Browser extension** and turn it on. NSS guides you:

1. In the browser open `chrome://extensions` (`edge://extensions`, `brave://extensions`) and turn on **Developer mode**.
2. Press **Load unpacked** and choose the `browser_extension` folder. **Copy folder path** in NSS gives you the right one.
3. Press the NSS button in the browser and type the 6-digit code NSS shows. You do it once.

<p align="center"><img src="NSS_desktop/screenshots/browser.png" alt="NSS suggesting two accounts under the login box of a website" width="56%"></p>

The browser says that the extension can read and change data on websites. It needs that to find login boxes: [here is what it does with it](#the-browser-extension).

## First start

1. **Choose a master password**, the only one you will have to remember. Four random words work well, for example `tomato lantern bicycle orbit`.
2. **Scan the QR code** with Google Authenticator, Microsoft Authenticator or a similar app, and type the 6-digit code.
3. **Write the 8 recovery codes on paper.** They are shown only once.
4. **Choose a file for the automatic backup.** You can also do it later.
5. **Add your first jar**, or log in to a website and press **Save**.

Do you already use NSS on another device? Choose **I already have a vault.json (import)** on the first screen instead.

## Every day

| You want to | Do this |
| --- | --- |
| Log in to a website on the computer | Click the page. With one account for that website, NSS fills it in. With more, choose from the list under the box |
| Log in to a website on the phone | Tap the login box, then NSS |
| Copy a password | Tap the jar, then **Copy password**. The clipboard is cleared after 30 seconds |
| Unlock with your finger or face | On the phone, **⚙ > Fingerprint** or **Face recognition** |
| Keep a backup | **⚙ > Automatic backup**, and choose a file |
| Move to another device | **⚙ > Export vault**, then **Import vault** there |
| Change when NSS locks itself | **⚙ > Auto-lock** |
| Change the colors | **⚙ > Theme**, eleven to choose from. The browser extension takes the one you choose on the computer |

<p align="center"><img src="NSS_desktop/screenshots/themes.png" alt="Six of the eleven color themes" width="80%"></p>

### If you lose something

Press **Help**, at the top left of the login screen, on the phone and on the computer.

| You lost | Do this |
| --- | --- |
| The master password | **Help > I forgot my password**, then a recovery code and the Authenticator code |
| The Authenticator | **Help > I lost my Authenticator**, then your password and a recovery code |
| Both | **Help > I forgot my password > I lost the Authenticator too**, then two different recovery codes |
| The device | Install NSS on the new one and choose **Help**, then your backup |
| The way into this vault, but you have a backup you can open | **Help > Reinstall NSS from a backup** |

**Reinstall NSS from a backup** is like a new installation that starts from your `.json` file:

- All the passwords in the file come back. Accounts added after that backup are not in it.
- It needs the Master Password **of that backup** and a code from its Authenticator. Its recovery codes work too. The file alone, or the file and the password alone, are not enough.
- The current vault is replaced only after the backup has really been opened, and a copy of it is kept. On the computer the copy is next to the vault, with the date in its name (`vault.before-restore-….bak`); on the phone it stays inside the app.
- Automatic backup is turned off, so that it does not write over a newer file. Turn it on again in ⚙.

Without the master password **and** the recovery codes nobody can open the vault, not even us.

> **Before you uninstall the Android app, export your vault.** Android erases it with the app.

### Coming from 1.0 or 1.1

1. **Export your vault first**, and keep the copy until you have checked that everything is there.
2. Update NSS on **all** your devices. Older versions cannot open a vault converted by 2.0.
   **On Android** 2.0 is signed with a new key, so it cannot install over 1.x: check that you have the exported file **outside the app**, uninstall the old NSS, install the new one and choose **I already have a vault.json (import)**.
3. Log in with your password. NSS converts the vault and shows **8 new recovery codes**: save them, the old ones stop working.
4. Turn fingerprint or face unlock, autofill and the automatic backup on again.
5. When everything works, delete old backups and exports: the old codes still open them.

---

## How it protects you

| Part | What NSS uses |
| --- | --- |
| Vault | AES-256-GCM with a random 256-bit key. Everything is encrypted, website names too |
| Master password | Argon2id with 64 MiB of memory for every guess. At least 10 characters; common words, names and sequences are refused |
| Second step | 6-digit code from an authenticator app (TOTP); a code cannot be used twice |
| Recovery codes | 8 codes of 28 random characters (about 138 bits), each through Argon2id. A used code stops working |
| Wrong logins | A wait of 2, 4, 8, up to 60 seconds |
| Fingerprint and face | The vault key is kept by the phone's secure hardware (Android Keystore) |
| Clipboard | Cleared after 30 seconds and when NSS locks; on Windows it stays out of the clipboard history |
| Network | The Android app has no internet permission. The desktop app has no network code |

**Quantum computers** threaten public-key cryptography. NSS does not rely on it to protect your vault: AES-256 and Argon2id are not broken by any known quantum attack.

**AI** cannot break this encryption, but it can guess passwords the way people invent them. Use random words, with nothing about you.

### The browser extension

- **It is off** until you turn it on. Each browser is connected with a one-time code and can be disconnected at any time.
- **It keeps no passwords.** It asks NSS for one login, for the website you are on, only over https. NSS checks the website again before answering.
- **Nothing is filled before you touch the page**, so a page cannot collect logins just by being opened. A login is filled by itself only on the exact website saved with it. Look-alike addresses and frames of other websites get nothing.
- **The list and the Save question belong to NSS, not to the page.** A click counts only if the browser confirms that the window was fully visible, so a page cannot trick you by hiding it.
- **After you log in**, the login you typed stays in the browser's memory until you press **Save** or **Don't save**, for 3 minutes at most. It is never written to disk by the extension.
- **It never presses the login button** and never fills "new password" boxes.
- It talks to NSS through a private channel on your computer, protected by a key that changes at every start.

### Honest limits

- NSS has **not** had an independent professional audit. It was attacked with our own penetration tests before 1.0, and every version has automatic security tests.
- The extension was tested in Chrome on Linux. Edge and Brave use the same engine.
- A stolen vault file is only as safe as your master password. The Authenticator protects the login screen, not the file.
- A recovery code opens the vault file, like the password. Keep the codes offline.
- Face recognition is weaker than the fingerprint: some phones accept a photo.
- Whoever controls your device, for example with malware, can see what you see. With the extension connected and NSS unlocked, such a program could also ask for logins.

## Technical details

<details>
<summary><b>Where the data is</b></summary>

| | |
| --- | --- |
| Android | inside the app's private storage |
| Windows | `%APPDATA%\NSS\vault.json` |
| macOS, Linux | `~/.nss/vault.json` |

Phone and computer use the same file. On the desktop, `settings.json` next to it holds language, theme and similar choices, never passwords. The `NSS_VAULT_FILE` environment variable moves the vault elsewhere.

**Vault format, version 4:** `{"v", "kdf", "salt", "wrap", "rkdf", "rsalt", "rec", "nonce", "data"}`. `data` holds the accounts, encrypted with a random key. `wrap` is that key, encrypted with one derived from the master password; `rec` is the same key, once for each recovery code. The details are at the top of `vault.py` and `vault.js`. Vaults of NSS 1.0 and 1.1 still open and are converted at the first login.

</details>

<details>
<summary><b>Project layout</b></summary>

| Path | What it is |
| --- | --- |
| `NSS_mobile/docs/` | The app's screens and encryption (JavaScript): `app.js`, `vault.js`, `match.js`, `i18n.js`, `style.css` |
| `NSS_mobile/android/` | The Android side (Java): fingerprint, autofill, backup |
| `NSS_desktop/main.py` | The desktop window |
| `NSS_desktop/vault.py` | Encryption, login codes, recovery. No interface code |
| `NSS_desktop/build.bat`, `build.sh`, `build_app.py` | They make the program for Windows and Linux |
| `NSS_desktop/themes.py` | The colors of the eleven themes |
| `NSS_desktop/browser_extension/` | The extension for Chrome, Edge and Brave |
| `NSS_desktop/browser_link.py`, `nss_host.py`, `sitematch.py` | The desktop side of the extension |
| `media/` | The video |

</details>

<details>
<summary><b>Build the APK yourself</b></summary>

```bash
sudo apt-get install -y openjdk-17-jdk-headless aapt apksigner zipalign dalvik-exchange libandroid-23-java
cd NSS_mobile/android
COMPILE_JAR=$ANDROID_HOME/platforms/android-34/android.jar \
KEYSTORE=/path/to/your.jks KEYSTORE_PASS=... VERSION_NAME=2.0.0 VERSION_CODE=18 ./build-apk.sh
```

The result is `build/NSS.apk`. Always sign with the same key, or Android refuses the update, and raise `VERSION_CODE` every time. Never publish the key.

If you have only an unsigned APK, `python NSS_mobile/android/sign_apk.py` signs it with your key without the Android tools.

</details>

<details>
<summary><b>Run the tests</b></summary>

```bash
cd NSS_mobile && node tests/security.mjs     # Node 20 or newer

cd NSS_desktop                               # on Linux without a screen, put "xvfb-run -a" first
python tests/test_vault.py                   # encryption, codes, files
python tests/test_security.py                # tampered vaults, weak passwords
python tests/test_browser.py                 # the extension's side of NSS
python tests/test_v11.py                     # recovery, backup, reset
python tests/test_v12.py                     # vault format 4, conversion of older vaults
python tests/test_help.py                    # Help: lost password or Authenticator, restore from a backup
python tests/test_leave.py                   # lock when minimized
python tests/test_gui.py                     # the whole window
```

They use temporary data and never touch your vault.

</details>

## Questions, problems, ideas

Open an [issue](../../issues). For a security problem, use **Security > Report a vulnerability** instead, so it stays private until it is fixed.

NSS is free to use and its code is open to read, under its own [license](LICENSE). The lettering is [Sansita](https://github.com/Omnibus-Type/Sansita) (SIL Open Font License). What changed in each version is in the [release notes](../../releases).
