package app.dnmvault;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.os.Build;
import android.os.CancellationSignal;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyPermanentlyInvalidatedException;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.security.KeyStore;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Biometric unlock (Android 9+): fingerprint or face, whichever the phone offers as a "strong" biometric.
 *
 * Android lets apps protect a key only with biometrics that are strong enough (Class 3). Every fingerprint sensor on
 * Android 9+ qualifies; face unlock qualifies on phones with secure face hardware (for example recent Pixels). Where the
 * face unlock is only "convenience" grade, Android shows the fingerprint instead: that face check cannot protect a key,
 * so NSS does not accept it.
 *
 * The vault key (32 bytes, the result of Argon2 on the Master Password) is encrypted with an AES key that lives in the
 * phone's secure hardware (Android Keystore). That hardware key:
 *  - can only be used right after a successful strong biometric check (setUserAuthenticationRequired, per use);
 *  - is destroyed by Android if a fingerprint or face is added or removed (setInvalidatedByBiometricEnrollment), so a
 *    new finger or face never opens the vault: the Master Password is needed again;
 *  - never leaves the hardware. Only the encrypted vault key is stored, in this app's private storage (no backup).
 *
 * Quick unlock (Android 10+, chosen by the person, off by default) also accepts the face unlock that Android rates as
 * "convenience" grade (Class 2, for example most Samsung phones). That face check cannot protect a key, so in this mode:
 *  - the vault key is encrypted with a second hardware key that does not need a biometric, but works only while the
 *    phone's screen is unlocked (setUnlockedDeviceRequired);
 *  - the app uses that key only after Android's face (or fingerprint) window has said yes.
 * The face check is therefore done by the system and trusted by the app: on a rooted or deeply compromised phone it can
 * be skipped. Android also gives apps no way to know that a new face was added, so this mode cannot turn itself off then.
 */
final class Biometric {
    interface Result { void done(String json); }

    private static final String ALIAS = "nss_fingerprint_v1";     // names kept from the first builds: set-ups keep working
    private static final String PREFS = "nss_fingerprint";
    private static final String ALIAS_QUICK = "nss_quick_v1";
    private static final String PREFS_QUICK = "nss_quick";

    private Biometric() { }

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE); }

    private static SharedPreferences quickPrefs(Context c) { return c.getSharedPreferences(PREFS_QUICK, Context.MODE_PRIVATE); }

    static boolean enabled(Context c) { return prefs(c).contains("ct"); }

    static boolean quickEnabled(Context c) { return quickPrefs(c).contains("ct"); }

    /** "strong", "quick" or "" (nothing set up). */
    static String mode(Context c) { return enabled(c) ? "strong" : quickEnabled(c) ? "quick" : ""; }

    /** "unsupported", "none" (no fingerprint saved in the phone), "off" or "on". */
    static String status(Context c) {
        if (Build.VERSION.SDK_INT < 28) return "unsupported";
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                BiometricManager bm = c.getSystemService(BiometricManager.class);
                int r = Build.VERSION.SDK_INT >= 30 ? bm.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG) : bm.canAuthenticate();
                if (r == BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED) return "none";
                if (r != BiometricManager.BIOMETRIC_SUCCESS) return "unsupported";
                // Android 10 cannot ask for "strong" only: canAuthenticate() also says yes for a convenience-grade face, which
                // then fails in the key-protected window. There, count only a saved fingerprint.
                if (Build.VERSION.SDK_INT == 29 && !fingerprintEnrolled(c)) return "none";
            } else if (!c.getPackageManager().hasSystemFeature(PackageManager.FEATURE_FINGERPRINT)
                    && !c.getPackageManager().hasSystemFeature("android.hardware.biometrics.face")) {
                return "unsupported";
            }
        } catch (Throwable t) {
            return "unsupported";
        }
        return enabled(c) ? "on" : "off";
    }

    @SuppressWarnings("deprecation")
    private static boolean fingerprintEnrolled(Context c) {
        try {
            android.hardware.fingerprint.FingerprintManager fm = c.getSystemService(android.hardware.fingerprint.FingerprintManager.class);
            return fm != null && fm.isHardwareDetected() && fm.hasEnrolledFingerprints();
        } catch (Throwable t) {
            return false;
        }
    }

    /** Quick unlock: "unsupported", "none" (no face or fingerprint saved), "off" or "on". */
    static String quickStatus(Context c) {
        if (Build.VERSION.SDK_INT < 29) return "unsupported";
        try {
            BiometricManager bm = c.getSystemService(BiometricManager.class);
            int r = Build.VERSION.SDK_INT >= 30 ? bm.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_WEAK) : bm.canAuthenticate();
            if (r == BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED) return "none";
            if (r != BiometricManager.BIOMETRIC_SUCCESS) return "unsupported";
        } catch (Throwable t) {
            return "unsupported";
        }
        return quickEnabled(c) ? "on" : "off";
    }

    /** Which question to ask at the end of the first run: "f" fingerprint, "v" face, "fv" both, "" none. Android does not say whether a
     *  face is saved when there is a fingerprint too: a phone with a face reader then counts as having both. */
    static String kinds(Context c) {
        boolean finger = "off".equals(status(c)) && fingerprintEnrolled(c);
        boolean face = "off".equals(quickStatus(c)) && c.getPackageManager().hasSystemFeature("android.hardware.biometrics.face");
        return (finger ? "f" : "") + (face ? "v" : "");
    }

    private static void deleteKey(String alias) {
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            ks.deleteEntry(alias);
        } catch (Throwable ignored) { }
    }

    private static void disableStrong(Context c) { prefs(c).edit().clear().apply(); deleteKey(ALIAS); }

    private static void disableQuick(Context c) { quickPrefs(c).edit().clear().apply(); deleteKey(ALIAS_QUICK); }

    /** Turns off both kinds of unlock. */
    static void disable(Context c) { disableStrong(c); disableQuick(c); }

    private static SecretKey newQuickKey() throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        ks.deleteEntry(ALIAS_QUICK);
        KeyGenParameterSpec.Builder b = new KeyGenParameterSpec.Builder(ALIAS_QUICK, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .setUnlockedDeviceRequired(true);          // usable only while the phone's screen is unlocked
        KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        kg.init(b.build());
        return kg.generateKey();
    }

    /** Turns quick unlock on: asks for the face (or a fingerprint), then stores the vault key encrypted. */
    static void enableQuick(final Activity a, String vaultKeyB64, String[] texts, final Result r) {
        if (Build.VERSION.SDK_INT < 29) { r.done(json("enable", false, "unsupported", null)); return; }
        final byte[] secret;
        try {
            secret = Base64.decode(vaultKeyB64, Base64.NO_WRAP);
            if (secret.length != 32) throw new IllegalArgumentException();
        } catch (Throwable t) { r.done(json("enable", false, "failed", null)); return; }
        prompt(a, null, texts, "enable", r, new Done() {
            public String ok(Cipher unused) throws Exception {
                Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
                c.init(Cipher.ENCRYPT_MODE, newQuickKey());
                byte[] ct = c.doFinal(secret);
                java.util.Arrays.fill(secret, (byte) 0);
                disableStrong(a);                      // one kind of unlock at a time
                quickPrefs(a).edit()
                        .putString("iv", Base64.encodeToString(c.getIV(), Base64.NO_WRAP))
                        .putString("ct", Base64.encodeToString(ct, Base64.NO_WRAP))
                        .apply();
                return json("enable", true, null, null);
            }
        });
    }

    private static void unlockQuick(final Activity a, String[] texts, final Result r) {
        final byte[] iv, ct;
        try {
            iv = Base64.decode(quickPrefs(a).getString("iv", ""), Base64.NO_WRAP);
            ct = Base64.decode(quickPrefs(a).getString("ct", ""), Base64.NO_WRAP);
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            if (!ks.containsAlias(ALIAS_QUICK)) throw new KeyPermanentlyInvalidatedException();
        } catch (KeyPermanentlyInvalidatedException e) {
            disableQuick(a);
            r.done(json("unlock", false, "invalidated", null));
            return;
        } catch (Throwable t) {
            r.done(json("unlock", false, "failed", null));
            return;
        }
        prompt(a, null, texts, "unlock", r, new Done() {
            public String ok(Cipher unused) throws Exception {
                Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
                try {
                    c.init(Cipher.DECRYPT_MODE, existingKey(ALIAS_QUICK), new GCMParameterSpec(128, iv));
                } catch (KeyPermanentlyInvalidatedException e) {
                    disableQuick(a);
                    return json("unlock", false, "invalidated", null);
                }
                byte[] plain = c.doFinal(ct);
                String out = Base64.encodeToString(plain, Base64.NO_WRAP);
                java.util.Arrays.fill(plain, (byte) 0);
                return json("unlock", true, null, out);
            }
        });
    }

    private static SecretKey newKey() throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        ks.deleteEntry(ALIAS);
        KeyGenParameterSpec.Builder b = new KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .setUserAuthenticationRequired(true)
                .setInvalidatedByBiometricEnrollment(true);
        if (Build.VERSION.SDK_INT >= 30) b.setUserAuthenticationParameters(0, KeyProperties.AUTH_BIOMETRIC_STRONG);
        KeyGenerator kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        kg.init(b.build());
        return kg.generateKey();
    }

    private static SecretKey existingKey() throws Exception { return existingKey(ALIAS); }

    private static SecretKey existingKey(String alias) throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        return (SecretKey) ks.getKey(alias, null);
    }

    /** Turns fingerprint unlock on: asks for a fingerprint, then stores the vault key encrypted. */
    static void enable(final Activity a, String vaultKeyB64, String[] texts, final Result r) {
        if (Build.VERSION.SDK_INT < 28) { r.done(json("enable", false, "unsupported", null)); return; }
        final byte[] secret;
        try {
            secret = Base64.decode(vaultKeyB64, Base64.NO_WRAP);
            if (secret.length != 32) throw new IllegalArgumentException();
        } catch (Throwable t) { r.done(json("enable", false, "failed", null)); return; }
        final Cipher cipher;
        try {
            cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, newKey());
        } catch (Throwable t) { r.done(json("enable", false, "failed", null)); return; }
        prompt(a, cipher, texts, "enable", r, new Done() {
            public String ok(Cipher c) throws Exception {
                byte[] ct = c.doFinal(secret);
                java.util.Arrays.fill(secret, (byte) 0);
                disableQuick(a);                       // one kind of unlock at a time
                prefs(a).edit()
                        .putString("iv", Base64.encodeToString(c.getIV(), Base64.NO_WRAP))
                        .putString("ct", Base64.encodeToString(ct, Base64.NO_WRAP))
                        .apply();
                return json("enable", true, null, null);
            }
        });
    }

    /** Asks for a fingerprint and gives back the vault key. */
    static void unlock(final Activity a, String[] texts, final Result r) {
        if (Build.VERSION.SDK_INT >= 29 && !enabled(a) && quickEnabled(a)) { unlockQuick(a, texts, r); return; }
        if (Build.VERSION.SDK_INT < 28 || !enabled(a)) { r.done(json("unlock", false, "off", null)); return; }
        final Cipher cipher;
        final byte[] ct;
        try {
            byte[] iv = Base64.decode(prefs(a).getString("iv", ""), Base64.NO_WRAP);
            ct = Base64.decode(prefs(a).getString("ct", ""), Base64.NO_WRAP);
            SecretKey key = existingKey();
            if (key == null) throw new KeyPermanentlyInvalidatedException();
            cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, iv));
        } catch (KeyPermanentlyInvalidatedException e) {
            disableStrong(a);                 // a fingerprint was added or removed: the Master Password is needed again
            r.done(json("unlock", false, "invalidated", null));
            return;
        } catch (Throwable t) {
            r.done(json("unlock", false, "failed", null));
            return;
        }
        prompt(a, cipher, texts, "unlock", r, new Done() {
            public String ok(Cipher c) throws Exception {
                byte[] plain = c.doFinal(ct);
                String out = Base64.encodeToString(plain, Base64.NO_WRAP);
                java.util.Arrays.fill(plain, (byte) 0);
                return json("unlock", true, null, out);
            }
        });
    }

    private interface Done { String ok(Cipher c) throws Exception; }

    private static void prompt(final Activity a, final Cipher cipher, String[] texts, final String op, final Result r, final Done done) {
        final boolean[] answered = {false};
        BiometricPrompt.Builder pb = new BiometricPrompt.Builder(a)
                .setTitle(texts[0])
                .setSubtitle(texts[1])
                .setNegativeButton(texts[2], a.getMainExecutor(), new android.content.DialogInterface.OnClickListener() {
                    public void onClick(android.content.DialogInterface d, int w) {
                        if (!answered[0]) { answered[0] = true; r.done(json(op, false, "cancel", null)); }
                    }
                });
        // face: unlock as soon as the face is recognised, without an extra "Confirm" tap (Android 10+)
        if (Build.VERSION.SDK_INT >= 29) pb.setConfirmationRequired(false);
        // quick unlock (no cipher): any face or fingerprint that Android accepts, also convenience grade
        if (cipher == null && Build.VERSION.SDK_INT >= 30) pb.setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_WEAK);
        BiometricPrompt p = pb.build();
        BiometricPrompt.AuthenticationCallback cb =
                new BiometricPrompt.AuthenticationCallback() {
                    @Override
                    public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult res) {
                        if (answered[0]) return;
                        answered[0] = true;
                        try {
                            r.done(done.ok(cipher == null ? null : res.getCryptoObject().getCipher()));
                        } catch (Throwable t) {
                            r.done(json(op, false, "failed", null));
                        }
                    }

                    @Override
                    public void onAuthenticationError(int code, CharSequence msg) {
                        if (answered[0]) return;
                        answered[0] = true;
                        // CANCELED: Android closed the window itself (for example the app went to the background) -> ask again later.
                        // USER_CANCELED / TIMEOUT: the person went for the password.
                        String why = code == BiometricPrompt.BIOMETRIC_ERROR_CANCELED ? "interrupted"
                                : code == BiometricPrompt.BIOMETRIC_ERROR_USER_CANCELED || code == BiometricPrompt.BIOMETRIC_ERROR_TIMEOUT ? "cancel"
                                : code == BiometricPrompt.BIOMETRIC_ERROR_LOCKOUT || code == BiometricPrompt.BIOMETRIC_ERROR_LOCKOUT_PERMANENT ? "lockout"
                                : code == BiometricPrompt.BIOMETRIC_ERROR_NO_BIOMETRICS ? "none" : "failed";
                        r.done(json(op, false, why, null));
                    }
                    // onAuthenticationFailed (a finger that does not match): the system prompt stays open and says so.
                };
        if (cipher == null) p.authenticate(new CancellationSignal(), a.getMainExecutor(), cb);
        else p.authenticate(new BiometricPrompt.CryptoObject(cipher), new CancellationSignal(), a.getMainExecutor(), cb);
    }

    private static String json(String op, boolean ok, String error, String secret) {
        try {
            org.json.JSONObject o = new org.json.JSONObject().put("op", op).put("ok", ok);
            if (error != null) o.put("error", error);
            if (secret != null) o.put("secret", secret);
            return o.toString();
        } catch (org.json.JSONException e) {
            return "{\"op\":\"" + op + "\",\"ok\":false,\"error\":\"failed\"}";
        }
    }
}
