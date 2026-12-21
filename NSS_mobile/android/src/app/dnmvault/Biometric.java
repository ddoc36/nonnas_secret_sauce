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
 */
final class Biometric {
    interface Result { void done(String json); }

    private static final String ALIAS = "nss_fingerprint_v1";     // names kept from the first builds: set-ups keep working
    private static final String PREFS = "nss_fingerprint";

    private Biometric() { }

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE); }

    static boolean enabled(Context c) { return prefs(c).contains("ct"); }

    /** "unsupported", "none" (no fingerprint saved in the phone), "off" or "on". */
    static String status(Context c) {
        if (Build.VERSION.SDK_INT < 28) return "unsupported";
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                BiometricManager bm = c.getSystemService(BiometricManager.class);
                int r = Build.VERSION.SDK_INT >= 30 ? bm.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG) : bm.canAuthenticate();
                if (r == BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED) return "none";
                if (r != BiometricManager.BIOMETRIC_SUCCESS) return "unsupported";
            } else if (!c.getPackageManager().hasSystemFeature(PackageManager.FEATURE_FINGERPRINT)
                    && !c.getPackageManager().hasSystemFeature("android.hardware.biometrics.face")) {
                return "unsupported";
            }
        } catch (Throwable t) {
            return "unsupported";
        }
        return enabled(c) ? "on" : "off";
    }

    static void disable(Context c) {
        prefs(c).edit().clear().apply();
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            ks.deleteEntry(ALIAS);
        } catch (Throwable ignored) { }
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

    private static SecretKey existingKey() throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        return (SecretKey) ks.getKey(ALIAS, null);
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
            disable(a);                       // a fingerprint was added or removed: the Master Password is needed again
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

    private static void prompt(final Activity a, Cipher cipher, String[] texts, final String op, final Result r, final Done done) {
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
        BiometricPrompt p = pb.build();
        p.authenticate(new BiometricPrompt.CryptoObject(cipher), new CancellationSignal(), a.getMainExecutor(),
                new BiometricPrompt.AuthenticationCallback() {
                    @Override
                    public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult res) {
                        if (answered[0]) return;
                        answered[0] = true;
                        try {
                            r.done(done.ok(res.getCryptoObject().getCipher()));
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
                });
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
