package app.dnmvault;

import android.accounts.Account;
import android.accounts.AccountManager;
import android.accounts.AccountManagerFuture;
import android.accounts.AuthenticatorException;
import android.accounts.OperationCanceledException;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;

import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.json.JSONException;
import org.json.JSONObject;

/**
 * Google Drive for the page (drive.js decides what to do; this class only carries it out).
 *
 * - Android itself signs in: the person picks one of the phone's Google accounts and answers Google's question. NSS never sees the
 *   Google password, and keeps only the name of the account.
 * - The only permission asked for is "drive.appdata": NSS's own hidden folder, nothing else of the person's Drive.
 * - What goes up and down is the encrypted vault: the page encrypts and decrypts, this class cannot.
 */
class Drive {
    private static final String TYPE = "com.google", SCOPE = "oauth2:https://www.googleapis.com/auth/drive.appdata";
    private static final String PREFS = "nss_drive", NAME = "account";

    interface Page { void tell(String json); }                         // -> window.nssDrive(...)

    private final Activity activity;
    private final int request;                                         // number of the "choose an account" window
    private final Page page;
    private final ExecutorService line = Executors.newSingleThreadExecutor();      // one call at a time, in order
    private int connecting = -1;                                       // the question of the page that waits for the chosen account

    Drive(Activity activity, int request, Page page) {
        this.activity = activity;
        this.request = request;
        this.page = page;
    }

    /** Name of the connected account, or "". */
    String account() { return activity.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(NAME, ""); }

    /** The answer arrives in window.nssDrive({id: key, ok, value | error}). */
    void run(final String op, final String id, final String text, final int key) {
        if ("connect".equals(op)) {
            activity.runOnUiThread(new Runnable() { public void run() { choose(key); } });
            return;
        }
        later(key, new Job() { public Object run() throws DriveFile.Failed { return work(op, id, text); } });
    }

    private Object work(String op, String id, String text) throws DriveFile.Failed {
        if ("forget".equals(op)) {
            activity.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().clear().commit();
            return "";
        }
        final String name = account();
        if (name.isEmpty()) throw new DriveFile.Failed("auth");
        DriveFile f = new DriveFile(new DriveFile.Tokens() {
            public String get(String refused) throws DriveFile.Failed { return token(name, refused); }
        });
        switch (op) {
            case "find": return f.find();
            case "stamp": return f.stamp(id);
            case "read": return f.read(id);
            case "write": return f.write(id, text);
            case "create": return f.create(text);
            case "delete": f.delete(id); return "";
            case "revoke": f.revoke(); return "";
            default: throw new DriveFile.Failed("server");
        }
    }

    // ---------------------------------------------------------------- connecting
    private void choose(int key) {
        connecting = key;
        Account now = account().isEmpty() ? null : new Account(account(), TYPE);
        try {
            activity.startActivityForResult(googlePanel(now), request);
            return;
        } catch (Throwable t) { /* no Google Play services, or too old: Android's own window */ }
        try {
            activity.startActivityForResult(AccountManager.newChooseAccountIntent(now, null, new String[]{TYPE}, null, null, null, null), request);
        } catch (Throwable t) {                                        // a phone without Google
            connecting = -1;
            answer(key, null, "setup");
        }
    }

    /** Google's own "choose an account" panel, the one other apps show. Android's window cannot be read on some phones (white on white).
     *  The same request as AccountPicker in Google's library, which NSS does not need for anything else. The answer is the same too. */
    private static Intent googlePanel(Account now) {
        return new Intent("com.google.android.gms.common.account.CHOOSE_ACCOUNT").setPackage("com.google.android.gms")
                .putExtra("allowableAccountTypes", new String[]{TYPE})
                .putExtra("selectedAccount", now)
                .putExtra("alwaysPromptForAccount", true);             // also with only one account: the person sees which one it is
    }

    /** From MainActivity.onActivityResult: the person chose an account, or went back. */
    void chosen(int result, Intent data) {
        final int key = connecting;
        connecting = -1;
        final String name = result == Activity.RESULT_OK && data != null ? data.getStringExtra(AccountManager.KEY_ACCOUNT_NAME) : null;
        if (name == null || !TYPE.equals(data.getStringExtra(AccountManager.KEY_ACCOUNT_TYPE))) { answer(key, null, "cancelled"); return; }
        final AccountManagerFuture<Bundle> asked = AccountManager.get(activity)         // Android shows Google's question if it is needed
                .getAuthToken(new Account(name, TYPE), SCOPE, null, activity, null, null);
        later(key, new Job() {
            public Object run() throws DriveFile.Failed {
                final String first = tokenFrom(asked, 10);
                new DriveFile(new DriveFile.Tokens() {
                    public String get(String refused) throws DriveFile.Failed { return refused == null ? first : token(name, refused); }
                }).find();                                             // connected only if it really works
                activity.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(NAME, name).commit();
                return name;
            }
        });
    }

    /** A key for this account, without disturbing the person. */
    private String token(String name, String refused) throws DriveFile.Failed {
        AccountManager m = AccountManager.get(activity);
        if (refused != null) m.invalidateAuthToken(TYPE, refused);
        return tokenFrom(m.getAuthToken(new Account(name, TYPE), SCOPE, null, false, null, null), 1);
    }

    private static String tokenFrom(AccountManagerFuture<Bundle> asked, int minutes) throws DriveFile.Failed {
        try {
            String t = asked.getResult(minutes, TimeUnit.MINUTES).getString(AccountManager.KEY_AUTHTOKEN);
            if (t == null) throw new DriveFile.Failed("auth");
            return t;
        } catch (OperationCanceledException e) {
            throw new DriveFile.Failed("cancelled");
        } catch (IOException e) {
            throw new DriveFile.Failed("offline");
        } catch (AuthenticatorException e) {                           // Google does not know this copy of the app: package + signing key
            throw new DriveFile.Failed("setup");
        } catch (SecurityException e) {                                // the account is not on the phone any more
            throw new DriveFile.Failed("auth");
        }
    }

    // ----------------------------------------------------------------
    private interface Job { Object run() throws DriveFile.Failed; }

    private void later(final int key, final Job job) {
        try {
            line.execute(new Runnable() {
                public void run() {
                    try { answer(key, job.run(), null); }
                    catch (DriveFile.Failed e) { answer(key, null, e.kind); }
                    catch (Throwable t) { answer(key, null, "server"); }
                }
            });
        } catch (java.util.concurrent.RejectedExecutionException e) { /* NSS is closing */ }
    }

    private void answer(int key, Object value, String error) {
        if (key < 0) return;
        try {
            page.tell(new JSONObject().put("id", key).put("ok", error == null).put("value", value).put("error", error).toString());
        } catch (JSONException e) { /* cannot happen: only text and numbers */ }
    }

    void close() { line.shutdown(); }
}
