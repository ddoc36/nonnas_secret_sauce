#!/usr/bin/env bash
# Builds NSS.apk with command-line tools only: no Android Studio, no Gradle, no internet needed.
#
#   Ubuntu/Debian setup (once):
#     sudo apt-get install -y openjdk-17-jdk-headless aapt apksigner zipalign dalvik-exchange libandroid-23-java
#   Build:
#     ./build-apk.sh
#
# Optional environment variables:
#   VERSION_NAME   shown to the user (default 1.0.0)       VERSION_CODE   whole number that must grow with every release (default 1)
#   KEYSTORE       path of your signing key (.jks)          KEYSTORE_PASS  its password (key and keystore use the same one)
#   COMPILE_JAR    android.jar of SDK platform 30+ (needed for the autofill service)
#   KEY_ALIAS      alias inside the keystore (default dnmvault)
# Without KEYSTORE a throw-away key is created: fine to try the app, but each build is then signed with a DIFFERENT key
# and Android will refuse to update over an older install (you would have to uninstall first, which erases the vault).
set -euo pipefail
cd "$(dirname "$0")"

ANDROID_JAR="${ANDROID_JAR:-${COMPILE_JAR:-/usr/share/java/com.android.android-23.jar}}"     # for aapt (resources): platform 30 or newer, for the suggestion above the keyboard
# For javac: needs the autofill classes (Android 8+), which the old Debian android-23.jar lacks. Use the android.jar of any
# platform 30-34 from the Android SDK (sdkmanager "platforms;android-30" -> $ANDROID_HOME/platforms/android-30/android.jar).
# It is only used to compile; nothing from it is shipped in the APK.
COMPILE_JAR="${COMPILE_JAR:-$ANDROID_JAR}"
DX_JAR="${DX_JAR:-/usr/share/java/com.android.dx.jar}"
VERSION_NAME="${VERSION_NAME:-1.0.0}"
VERSION_CODE="${VERSION_CODE:-1}"
KEY_ALIAS="${KEY_ALIAS:-dnmvault}"
OUT=build

for tool in java javac keytool aapt zipalign apksigner; do
  command -v "$tool" >/dev/null || { echo "Missing tool: $tool (see the setup line at the top of this script)"; exit 1; }
done
[ -f "$COMPILE_JAR" ] && [ -f "$ANDROID_JAR" ] && [ -f "$DX_JAR" ] || { echo "Missing android.jar or dx.jar (set ANDROID_JAR / DX_JAR)"; exit 1; }

rm -rf "$OUT"; mkdir -p "$OUT/assets/web" "$OUT/classes"
cp -r ../docs/. "$OUT/assets/web/"                       # the web app is the whole app

echo "1/5 resources, manifest and assets"
aapt package -f -M AndroidManifest.xml -S res -A "$OUT/assets" -I "$ANDROID_JAR" \
  --min-sdk-version 24 --target-sdk-version 34 \
  --version-code "$VERSION_CODE" --version-name "$VERSION_NAME" -F "$OUT/unsigned.apk"

echo "2/5 compiling Java"
javac -nowarn -source 8 -target 8 -bootclasspath "$COMPILE_JAR" -d "$OUT/classes" $(find src -name '*.java') 2>&1 | grep -v "^Note:\|warning: \[options\]\|^1 warning\|^[0-9]* warnings" || true
[ -f "$OUT/classes/app/dnmvault/NssAutofillService.class" ] || { echo "Compilation failed (autofill needs COMPILE_JAR from an Android SDK platform 30 or newer)"; exit 1; }

echo "3/5 converting to Android bytecode"
java -cp "$DX_JAR" com.android.dx.command.Main --dex --min-sdk-version=24 --output="$OUT/classes.dex" "$OUT/classes"
(cd "$OUT" && aapt add unsigned.apk classes.dex >/dev/null)

echo "4/5 aligning"
zipalign -p -f 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"

echo "5/5 signing"
if [ -z "${KEYSTORE:-}" ]; then
  KEYSTORE="$OUT/throwaway.jks"; KEYSTORE_PASS="$(head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 20)"
  keytool -genkeypair -keystore "$KEYSTORE" -alias "$KEY_ALIAS" -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass "$KEYSTORE_PASS" -keypass "$KEYSTORE_PASS" -dname "CN=NSS (throw-away key)" >/dev/null 2>&1
  echo "  (no KEYSTORE given: signed with a throw-away key)"
fi
: "${KEYSTORE_PASS:?Set KEYSTORE_PASS with the password of your keystore}"
KS_PASS="$KEYSTORE_PASS" apksigner sign --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" \
  --ks-pass env:KS_PASS --key-pass env:KS_PASS --out "$OUT/NSS.apk" "$OUT/aligned.apk"
apksigner verify --print-certs "$OUT/NSS.apk" | head -3
echo "Done: android/$OUT/NSS.apk"
