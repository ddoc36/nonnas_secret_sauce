<p align="center">
  <img src="NSS_mobile/docs/icons/icon-512.png" alt="NSS logo: a tomato shaped like a shield, with a green keyhole" width="140">
</p>
<h1 align="center">NSS, Nonna's Secret Sauce</h1>
<p align="center"><b>English</b> &middot; <a href="README.it.md">Italiano</a></p>
<p align="center">
  <b>The password manager that remembers, so you don't have to.</b><br>
  Free, encrypted, for Android, Windows and Linux. In English and Italian.
</p>
<p align="center">
  <a href="../../releases/latest/download/NSS.apk"><img src="media/button_android.svg" alt="Download NSS for Android" height="56"></a>&nbsp;
  <a href="#windows"><img src="media/button_windows.svg" alt="Windows" height="56"></a>&nbsp;
  <a href="#linux"><img src="media/button_linux.svg" alt="Linux" height="56"></a>
</p>
<p align="center">
  <a href="#install">Install</a> &middot; <a href="#first-start">First start</a> &middot; <a href="#every-day">Every day</a> &middot; <a href="#how-it-protects-you">Security</a>
</p>

https://github.com/user-attachments/assets/3ab68e3a-bf37-4b62-b60e-494834dcb973

<p align="center"><sub>NSS in 43 seconds. If the video does not play here, <a href="../../raw/main/media/NSS_spot_en.mp4">download it</a>.</sub></p>

In NSS every account has its own shape of pasta: tap it, and you are in. The ones you use most get a bigger place.

- **It fills in your logins** in the browser of your phone and of your computer.
- **It saves the new ones.** Once you are in on a website that is new to NSS, a card shows the website, the username and the password: **Save** or **Don't save**.
- **It makes strong passwords**, twenty random characters in one tap.
- **It stays with you.** No subscription, no tracking, no server of ours. It works without the internet.
- **It can keep your phone and computers the same**, through your own Google Drive, if you want. Google gets only the encrypted vault.
- **It has a way back in.** Recovery codes let you choose a new master password.

<p align="center">
  <img src="NSS_mobile/screenshots/unlock.png" alt="Android: the unlock screen" width="19%">
  <img src="NSS_mobile/screenshots/home.png" alt="Android: accounts as colored tiles, each with a shape of pasta" width="19%">
  <img src="NSS_desktop/screenshots/vault.png" alt="Desktop: the most used account has the largest tile" width="58%">
</p>

## Install

### Android

Android 7 or newer. Filling in logins needs Android 9.

1. On your phone, **[download NSS.apk](../../releases/latest/download/NSS.apk)**.
2. Open the file and allow the install when Android asks.
3. Open **NSS** and follow [First start](#first-start).

**To let NSS fill in and save your logins:**

1. In NSS open **Settings** and turn on **Autofill service**. Android opens: choose **NSS**.
2. Go back to NSS. Then press **Browser**, choose yours and open its settings. In Chrome, choose **Autofill using another service** and restart it.

That is all: tap a login box and NSS suggests your account, without leaving the browser. After you sign in with a new password, Android asks whether to save it; press **Save** and NSS shows its card, where you can check the password and correct the username. So that two apps do not ask you to save the same login, [turn off your browser's own password saving](#phone-browser).

### Windows

1. Install **[Python](https://www.python.org/downloads/)**. In its first window tick **Add python.exe to PATH**.
2. **[Download NSS](../../archive/refs/heads/main.zip)** and unzip the file.
3. Open the `NSS_desktop` folder and double-click **`build.bat`**. When it asks where to save the program, press **Enter**. It takes a few minutes and needs the internet.
4. Open `dist`, then `NSS`, and double-click **`NSS.exe`**.

### Linux

1. On Ubuntu and Debian, open a terminal and run:

```bash
sudo apt install python3-tk python3-venv python3-dev binutils
```

2. **[Download NSS](../../archive/refs/heads/main.zip)** and unzip the file.
3. Open a terminal in the `NSS_desktop` folder and run the line below. When it asks where to save the program, press **Enter**.

```bash
bash build.sh
```

4. Open `dist`, then `NSS`, and start **`NSS`**.

Do you want the program in another folder, or an older version? See [More about installing](#more-install).

### Chrome, Edge and Brave on the computer

In NSS open **Settings > Browser extension** and turn it on. A guide stays on the screen while you work:

1. **Choose your browser.** NSS opens it and copies the address you need.
2. **Paste the address** in the bar at the top, press Enter and turn on **Developer mode**.
3. Press **Load unpacked** and choose the folder: **Copy**, in NSS, gives you its path.
4. Press the NSS button in the browser and **type the 6-digit code** NSS shows. You do it once.

<p align="center"><img src="NSS_desktop/screenshots/browser.png" alt="NSS suggesting two accounts under the login box of a website" width="56%"></p>

The browser says that the extension can read and change data on websites. It needs that to find login boxes: [here is what it does with it](#the-browser-extension).

## First start

NSS asks one thing at a time. **This is my first device** makes a new vault:

1. **Choose a master password**, the only one you will have to remember. Four random words work well, for example `tomato lantern bicycle orbit`.
2. **Link your Authenticator** (Google Authenticator, Microsoft Authenticator or a similar app) and type the 6-digit code. On the computer you scan a QR code; on the phone NSS opens the app for you.
3. **Save the 8 recovery codes**: copy them or print them. They are shown only once.
4. **Connect Google Drive** if you want the same accounts on your other devices, or do it [later](#google-drive).

**I already use NSS elsewhere** brings your accounts here, from Google Drive or from a backup file. Use the master password and the Authenticator code you already have: there is nothing new to add to the Authenticator.

At the end the phone asks if you want to get in with your fingerprint or face, and NSS asks if it should [tell you about new versions](#new-versions).

## Every day

| You want to | Do this |
| --- | --- |
| Log in to a website on the computer | Click the page. With one account for that website, NSS fills it in. With more, choose from the list under the box |
| Log in to a website on the phone | Tap the login box, then NSS |
| Copy a password | Tap the account, then the copy icon next to the password. The clipboard is cleared after 30 seconds |
| Check what you typed | Press the eye in any password box |
| Save a new login | Sign in as usual. When you are in, press **Save** on the NSS card; the pencil corrects the username |
| Unlock with your finger or face | On the phone, **Settings > Fingerprint** or **Face recognition** |
| Have the same accounts everywhere | **Settings > Google Drive** on each device |
| Keep a copy in a file | **Settings > Export vault** |
| Change the picture of an account | Tap it, then **Edit**: fourteen shapes of pasta, sixteen colors, or your own icon. A few more shapes are hidden: you have to find them |
| Find an account | Tap the magnifying glass and write a part of its name |
| Switch between light and dark | The sun and moon button |
| Change language | The round button with **EN** or **IT** |
| Choose which shapes and colors are offered | **Settings > Personalization** |
| Get help | **Help** on the login screen |
| Change when NSS locks itself | **Settings > Auto-lock** |
| Have all the tiles equal | **Settings > Bigger when used more** |

Tiles grow with use: a password you copy and a login that NSS fills in both count. The most used account gets the large tile, the next two a medium one, and nothing gets bigger than that. The places are decided when you unlock, so nothing moves under your finger.

### Google Drive

In **Settings > Google Drive** press **Connect Google account**, on every device, with the same account.

- **How fast:** while NSS is open and unlocked, a change reaches the other devices in a few seconds. A device that is locked or closed gets it as soon as you unlock it.
- **What Google gets:** the encrypted vault, in a hidden folder that only NSS can open. Not your master password, not the names of the websites. NSS cannot see the rest of your Drive.
- **Changes on two devices at once** are put together account by account; if both changed the same account, the last change stays.
- **If each device already has its own vault**, the second one asks for the password and the Authenticator code of the first, then puts the accounts together. From then on both use that password and that Authenticator.
- **To stop:** **Disconnect** leaves everything where it is. **Disconnect and delete the copy** also erases the file on Drive and stops the other devices.

Does it say that Google Drive is not set up? NSS has to be [registered with Google](#set-up-google-drive) first, by whoever builds it.

### New versions

If you say yes, NSS asks GitHub once a day for the number of the last release. When there is a newer one, a notice stands above your accounts every time you open NSS, until you install it. GitHub sees your internet address, like every website you open, and nothing about your vault. NSS never downloads or installs anything by itself. You can change your mind, or check by hand, in **Settings > Updates**.

### If you lose something

Press **Help**, at the top left of the login screen, on the phone and on the computer.

| You lost | Do this |
| --- | --- |
| The master password | **Help > I forgot my password**, then a recovery code and the Authenticator code |
| The Authenticator | **Help > I lost my Authenticator**, then your password and a recovery code |
| Both | **Help > I forgot my password > I lost the Authenticator too**, then two different recovery codes |
| The device | Install NSS on the new one and choose **I already use NSS elsewhere**: from Google Drive or from your file |
| The way into this vault, but you have a backup you can open | **Help > Reinstall NSS from a backup** |

**Reinstall NSS from a backup** is like a new installation that starts from your `.json` file, or from the copy on Google Drive:

- All the passwords in the file come back. Accounts added after that backup are not in it.
- It needs the Master Password **of that backup** and a code from its Authenticator. Its recovery codes work too. The file alone, or the file and the password alone, are not enough.
- The current vault is replaced only after the backup has really been opened, and a copy of it is kept. On the computer the copy is next to the vault, with the date in its name (`vault.before-restore-….bak`); on the phone it stays inside the app.

Without the master password **and** the recovery codes nobody can open the vault, not even us.

> **Before you uninstall the Android app, export your vault.** Android erases it with the app.

### Coming from 2.0

Install 2.1 over 2.0: the vault stays where it is. Three things changed:

- Every account gets a shape of pasta and a color; you can change them with **Edit**. The color themes are gone.
- The automatic backup file is gone: Google Drive takes its place, and **Export vault** still makes a file when you want one. NSS does not touch the backup file you already have. Delete it when you no longer need it.
- The Android app now asks for the internet permission. It uses it only for Google Drive and, if you say yes, to look for new versions.

### Coming from 1.0 or 1.1

1. **Export your vault first**, and keep the copy until you have checked that everything is there.
2. Update NSS on **all** your devices. Older versions cannot open a vault converted by 2.0.
   **On Android** 2.0 is signed with a new key, so it cannot install over 1.x: check that you have the exported file **outside the app**, uninstall the old NSS, install the new one and choose **I have a backup file**.
3. Log in with your password. NSS converts the vault and shows **8 new recovery codes**: save them, the old ones stop working.
4. Turn fingerprint or face unlock and autofill on again.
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
| Network | Used for Google Drive, only if you connect an account, and to ask GitHub for the last version number, only if you say yes or press **Check now**. Nothing else. On the phone the page that holds your passwords has no network at all |
| Google Drive | The file is the same encrypted vault. NSS asks only for its own hidden folder (`drive.appdata`). On the computer the Google key is kept inside the encrypted vault; on the phone Android keeps it |

**Quantum computers** threaten public-key cryptography. NSS does not rely on it to protect your vault: AES-256 and Argon2id are not broken by any known quantum attack.

**AI** cannot break this encryption, but it can guess passwords the way people invent them. Use random words, with nothing about you.

### The browser extension

- **It is off** until you turn it on. Each browser is connected with a one-time code and can be disconnected at any time.
- **It keeps no passwords.** It asks NSS for one login, for the website you are on, only over https. NSS checks the website again before answering.
- **Nothing is filled before you touch the page**, so a page cannot collect logins just by being opened. A login is filled by itself only on the exact website saved with it. Look-alike addresses and frames of other websites get nothing.
- **The list and the Save question belong to NSS, not to the page.** A click counts only if the browser confirms that the window was fully visible, so a page cannot trick you by hiding it.
- **It asks to save only after you are in**: never after the email alone, and not while the password box is still on the page.
- **After you log in**, the login you typed stays in the browser's memory until you press **Save** or **Don't save**, for 3 minutes at most. It is never written to disk by the extension.
- **It never presses the login button** and never fills "new password" boxes.
- It talks to NSS through a private channel on your computer, protected by a key that changes at every start.

### Honest limits

- NSS has **not** had an independent professional audit. It was attacked with our own penetration tests before 1.0, and every version has automatic security tests.
- The extension was tested in Chrome on Linux. Edge and Brave use the same engine.
- A stolen vault file is only as safe as your master password. The Authenticator protects the login screen, not the file. The copy on Google Drive is such a file: whoever enters your Google account could take it and try passwords on it. If you connect Drive, use a long master password and protect the Google account with two steps.
- After you change the master password, an older copy that somebody already took still opens with the old one.
- A recovery code opens the vault file, like the password. Keep the codes offline.
- Face recognition is weaker than the fingerprint: some phones accept a photo.
- Whoever controls your device, for example with malware, can see what you see. With the extension connected and NSS unlocked, such a program could also ask for logins.

## Technical details

<details>
<summary><b id="more-install">More about installing on Windows and Linux</b></summary>

**Another folder.** When `build.bat` or `build.sh` asks where to save the program, write the whole path, for example `C:\Programs` or `~/apps`. If you press Enter it uses `NSS_desktop/dist`.

**On Windows and Linux** keep the whole `NSS` folder together: the program does not work alone. You can move the folder later, and once the program works you can delete the code. Your vault is [somewhere else](#technical-details), so it is not touched. If you use the browser extension, load it again from the new place.

**Python** must be 3.10 or newer.

**Another version.** Open the one you want in [Releases](../../releases): `NSS.apk` is for Android, **Source code (zip)** is for Windows and Linux.

**Start it with Python.** Without making the program, from a terminal in the `NSS_desktop` folder. On Linux:

```bash
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
python main.py
```

The next times, only `. venv/bin/activate` and `python main.py` are needed.

</details>

<details>
<summary><b id="phone-browser">Set up your phone's browser</b></summary>

**If you use autofill, turn off your browser's own password saving too.** Otherwise the browser and NSS both offer to fill in and to save, one over the other. What you already saved in the browser is not deleted: add it to NSS before you rely on it.

**Chrome** (135 or newer), after you have chosen NSS as above:

1. In Chrome tap **⋮ > Settings > Autofill and passwords > Google Password Manager**, then the gear at the bottom right, and turn off **Offer to save passwords**.
2. Go back to **Settings > Autofill and passwords > Autofill settings** and choose **Autofill using another service**. NSS can take you to this setting.
3. Tap **Restart Chrome**.

Chrome then stops filling in addresses and cards from Google too. To go back, choose **Autofill with Google**.

**Other browsers** (the names can change with the version):

| Browser | What to do |
|---|---|
| Firefox | **Settings > Passwords > Save passwords > Never save**, then turn off **Autofill in Firefox** |
| Samsung Internet | In the settings for user names and passwords, turn off **Save sign-in info** and **Auto sign-in** |
| Brave | Under **Autofill services** choose **Autofill using another service** and restart Brave, then turn off password saving in the password settings |
| Edge and others | In the password settings, turn off the offer to save passwords. If there is an option to use another autofill service, choose it |

</details>

<details>
<summary><b>Where the data is</b></summary>

| | |
| --- | --- |
| Android | inside the app's private storage |
| Windows | `%APPDATA%\NSS\vault.json` |
| Linux | `~/.nss/vault.json` |

Phone and computer use the same file. On the desktop, `settings.json` next to it holds language and similar choices, never passwords. The `NSS_VAULT_FILE` environment variable moves the vault elsewhere.

**Vault format, version 4:** `{"v", "kdf", "salt", "wrap", "rkdf", "rsalt", "rec", "nonce", "data"}`. `data` holds the accounts, encrypted with a random key. `wrap` is that key, encrypted with one derived from the master password; `rec` is the same key, once for each recovery code. The details are at the top of `vault.py` and `vault.js`. Vaults of NSS 1.0 and 1.1 still open and are converted at the first login.

</details>

<details>
<summary><b>Project layout</b></summary>

| Path | What it is |
| --- | --- |
| `NSS_mobile/docs/` | The app's screens and encryption (JavaScript): `app.js`, `vault.js`, `sync.js`, `drive.js`, `match.js`, `i18n.js`, `style.css` |
| `NSS_mobile/android/` | The Android side (Java): fingerprint, autofill, Google Drive, printing, new versions |
| `NSS_desktop/main.py` | The desktop window |
| `NSS_desktop/vault.py` | Encryption, login codes, recovery. No interface code |
| `NSS_desktop/build.bat`, `build.sh`, `build_app.py` | They make the program for Windows and Linux |
| `NSS_desktop/look.py`, `tiles_tk.py`, `motion.py` | Colors, shapes of pasta and the tiles |
| `NSS_desktop/gdrive.py`, `drive_sync.py`, `sync.py` | Google Drive: the network, when to sync, how two copies are put together |
| `NSS_desktop/printer.py`, `news.py`, `support.py` | Printing the recovery codes, looking for a new version, the donation button |
| `NSS_desktop/browser_extension/` | The extension for Chrome, Edge and Brave |
| `NSS_desktop/browser_link.py`, `nss_host.py`, `sitematch.py` | The desktop side of the extension |
| `media/` | The videos, in English and Italian, and the buttons of this page |

</details>

<details>
<summary><b id="set-up-google-drive">Set up Google Drive (for whoever builds NSS)</b></summary>

Google wants every program that uses Drive to be registered. It is free and done once, at [console.cloud.google.com](https://console.cloud.google.com):

1. Make a project, then in **APIs & Services > Library** turn on the **Google Drive API**.
2. In **Google Auth Platform** write the name of the app and your address, and choose **External**. Under **Data access** add the scope `https://www.googleapis.com/auth/drive.appdata`.
3. Under **Audience** press **Publish app**, so that it says **In production**. While it says "Testing", Google disconnects every device after 7 days.
4. **Computer:** under **Clients** make one of type **Desktop app** and download its JSON. Rename it `google_client.json` and put it in `NSS_desktop`, next to `main.py`, before you start or build NSS.
5. **Android:** make another client of type **Android**, in the same project, with package name `app.dnmvault` and the SHA-1 of the key that signs your APK:

```bash
keytool -list -v -keystore /path/to/your.jks
```

Nothing goes into the app: Google recognizes it by that signature. An APK signed with another key cannot connect.

`google_client.json` holds no password of anybody, but do not publish it: others could pass off their program as yours.

</details>

<details>
<summary><b>Build the APK yourself</b></summary>

```bash
sudo apt-get install -y openjdk-17-jdk-headless aapt apksigner zipalign dalvik-exchange libandroid-23-java
cd NSS_mobile/android
COMPILE_JAR=$ANDROID_HOME/platforms/android-34/android.jar \
KEYSTORE=/path/to/your.jks KEYSTORE_PASS=... VERSION_NAME=2.1.1 VERSION_CODE=21 ./build-apk.sh
```

The result is `build/NSS.apk`. Always sign with the same key, or Android refuses the update, and raise `VERSION_CODE` every time. Never publish the key.

If you have only an unsigned APK, `python NSS_mobile/android/sign_apk.py` signs it with your key without the Android tools.

</details>

<details>
<summary><b>Run the tests</b></summary>

```bash
cd NSS_mobile                                # Node 20 or newer
node tests/security.mjs
node tests/sync.mjs                          # putting two copies together

cd ../NSS_desktop                            # on Linux without a screen, put "xvfb-run -a" first
python tests/test_vault.py                   # encryption, codes, files
python tests/test_security.py                # tampered vaults, weak passwords
python tests/test_browser.py                 # the extension's side of NSS
python tests/test_browser_setup.py           # the guide that adds the extension
python tests/test_first_run.py               # first start, on the first device and on the others
python tests/test_v11.py                     # recovery, reset
python tests/test_v12.py                     # vault format 4, conversion of older vaults
python tests/test_help.py                    # Help: lost password or Authenticator, restore from a backup
python tests/test_leave.py                   # lock when minimized
python tests/test_sync.py                    # Google Drive, with a pretend Google
python tests/test_drive_gui.py               # Google Drive in the window
python tests/test_gui.py                     # the whole window
```

They use temporary data and never touch your vault.

</details>

## Questions, problems, ideas

Open an [issue](../../issues). For a security problem, use **Security > Report a vulnerability** instead, so it stays private until it is fixed. How NSS treats data is in the [privacy](PRIVACY.md) page.

NSS is free to use and its code is open to read, under its own [license](LICENSE). The lettering is [Onest](https://github.com/simpals/onest) (SIL Open Font License). What changed in each version is in the [release notes](../../releases).
