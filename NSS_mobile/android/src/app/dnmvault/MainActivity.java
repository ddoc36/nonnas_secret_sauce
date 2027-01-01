package app.dnmvault;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.print.PrintManager;
import android.text.TextUtils;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.Charset;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/**
 * NSS (Nonna's Secret Sauce) for Android: a thin shell around the web app in assets/web.
 *
 * - The files are served from a private https address that exists only inside the app.
 * - Every other request (any other host, any other scheme) is blocked: the page has no network. The app itself uses it only for
 *   Google Drive, if the person connects an account (Drive.java), and to look for a new version, if the person says yes (News.java).
 * - Screenshots and the recent-apps thumbnail are disabled (FLAG_SECURE).
 * - A small bridge (DNMNative) gives the page what a browser cannot: sensitive-flagged clipboard copies,
 *   saving the exported file, Google Drive, printing the recovery codes and opening an Authenticator app.
 */
public class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String START = "https://" + HOST + "/index.html";
    private static final String CLIP_LABEL = "NSS";
    private static final int REQ_OPEN = 1;
    private static final int REQ_SAVE = 2;
    private static final int REQ_ACCOUNT = 3;

    private WebView web;
    private WebView paper;                     // the page being printed: Android reads it until the print window closes
    private ValueCallback<Uri[]> chooser;
    private byte[] pendingSave;
    private Drive drive;
    private Drive.Page page;                  // where the answers of Drive.java and News.java go

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);

        web = new WebView(this);
        web.setBackgroundColor(pageColor());
        setContentView(web);
        paintBars();
        web.setFilterTouchesWhenObscured(true);   // ignore taps while another app draws over NSS (tapjacking)
        try {                                  // do not offer to save the Master Password in a password service (Android 8+)
            View.class.getMethod("setImportantForAutofill", int.class).invoke(web, 8);
        } catch (Throwable ignored) { }

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // where the encrypted vault is stored
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setBlockNetworkLoads(true);          // the page has no network, even if the app has it for Google Drive
        s.setGeolocationEnabled(false);
        s.setSaveFormData(false);
        s.setSupportMultipleWindows(false);
        s.setUserAgentString(s.getUserAgentString() + " DNMVaultApp");

        page = new Drive.Page() {
            public void tell(final String json) {
                runOnUiThread(new Runnable() {
                    public void run() { if (web != null) web.evaluateJavascript("window.nssDrive && window.nssDrive(" + json + ")", null); }
                });
            }
        };
        drive = new Drive(this, REQ_ACCOUNT, page);
        web.addJavascriptInterface(new Bridge(), "DNMNative");
        web.setWebViewClient(new AppClient());
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (chooser != null) chooser.onReceiveValue(null);
                chooser = callback;
                String type = "*/*";
                String[] accept = params.getAcceptTypes();
                if (accept != null && accept.length > 0 && accept[0] != null && accept[0].startsWith("image")) type = "image/*";
                Intent pick = new Intent(Intent.ACTION_GET_CONTENT);
                pick.addCategory(Intent.CATEGORY_OPENABLE);
                pick.setType(type);
                try {
                    startActivityForResult(pick, REQ_OPEN);
                } catch (ActivityNotFoundException e) {
                    chooser = null;
                    return false;
                }
                return true;
            }
        });
        web.loadUrl(START);
    }

    // ---------------------------------------------------------------- serving the app's own files
    private class AppClient extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri u = request.getUrl();
            if (!"https".equals(u.getScheme()) || !HOST.equals(u.getHost())) return reply(403, "text/plain", null);
            String path = u.getPath();
            if (path == null || path.equals("/")) path = "/index.html";
            if (path.contains("..")) return reply(404, "text/plain", null);
            try {
                return reply(200, mime(path), getAssets().open("web" + path));
            } catch (IOException e) {
                return reply(404, "text/plain", null);
            }
        }

        @SuppressWarnings("deprecation")
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, String url) {
            Uri u = Uri.parse(url);
            return !("https".equals(u.getScheme()) && HOST.equals(u.getHost()));   // never leave the app
        }
    }

    private static WebResourceResponse reply(int code, String mime, InputStream body) {
        Map<String, String> headers = new HashMap<String, String>();
        headers.put("Cache-Control", "no-store");
        headers.put("X-Content-Type-Options", "nosniff");
        if (body == null) body = new ByteArrayInputStream(new byte[0]);
        String encoding = mime.startsWith("text/") || mime.contains("json") || mime.contains("javascript") || mime.contains("svg") ? "UTF-8" : null;
        return new WebResourceResponse(mime, encoding, code, code == 200 ? "OK" : "Blocked", headers, body);
    }

    private static String mime(String path) {
        String p = path.toLowerCase(Locale.ROOT);
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".js") || p.endsWith(".mjs")) return "text/javascript";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".woff2")) return "font/woff2";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".ico")) return "image/x-icon";
        if (p.endsWith(".webmanifest") || p.endsWith(".json")) return "application/json";
        if (p.endsWith(".wasm")) return "application/wasm";
        if (p.endsWith(".txt")) return "text/plain";
        return "application/octet-stream";
    }

    // ---------------------------------------------------------------- autofill hooks (AutofillActivity overrides them)
    String autofillContextJson() { return ""; }
    int pageColor() { return light(this) ? 0xFFFAF5EF : 0xFF000000; }
    int navColor() { return pageColor(); }

    /** The theme the person chose with the sun and moon button: the page keeps it, this is the copy for what Android draws. */
    static boolean light(android.content.Context c) { return c.getSharedPreferences("nss_ui", MODE_PRIVATE).getBoolean("light", false); }

    @SuppressWarnings("deprecation")
    private void paintBars() {
        boolean light = light(this);
        boolean own = pageColor() != 0;                        // the autofill sheet leaves the status bar see-through
        if (own) getWindow().setStatusBarColor(pageColor());
        getWindow().setNavigationBarColor(navColor());
        int flags = 0;
        if (light && own) flags |= 0x00002000;                 // dark icons on the status bar (Android 6+)
        if (light) flags |= 0x00000010;                        // dark icons on the navigation bar (Android 8+)
        getWindow().getDecorView().setSystemUiVisibility(flags);
        if (web != null) web.setBackgroundColor(pageColor());
    }
    boolean deliverFill(String user, String pass) { return false; }
    void finishAutofill() { }

    // ---------------------------------------------------------------- what the page can ask the app to do
    private class Bridge {
        @JavascriptInterface
        public void setTheme(final boolean light) {
            getSharedPreferences("nss_ui", MODE_PRIVATE).edit().putBoolean("light", light).apply();
            runOnUiThread(new Runnable() { public void run() { paintBars(); } });
        }

        /** {"mode":"fill"|"save","domain":"..."} when Android's autofill opened NSS, otherwise "". */
        @JavascriptInterface
        public String autofillContext() { return autofillContextJson(); }

        /** Hands ONE login (the one the person tapped) back to the browser's form. */
        @JavascriptInterface
        public boolean autofillPick(String user, String pass) { return deliverFill(user, pass); }

        /** The login Android offered to save, as {"domain","user","pass"}, or "" if there is none (or it expired). */
        @JavascriptInterface
        public String pendingSave() {
            String[] p = PendingStore.get();
            if (p == null) return "";
            try {
                return new org.json.JSONObject().put("domain", p[0]).put("user", p[1]).put("pass", p[2]).toString();
            } catch (org.json.JSONException e) {
                return "";
            }
        }

        @JavascriptInterface
        public void clearPendingSave() { PendingStore.clear(); }

        @JavascriptInterface
        public void finishAutofill() {
            runOnUiThread(new Runnable() { public void run() { MainActivity.this.finishAutofill(); } });
        }

        // ------------- fingerprint (Android 9+)
        /** "unsupported", "none" (no fingerprint saved in the phone), "off" or "on". */
        @JavascriptInterface
        public String bioStatus() { return Biometric.status(MainActivity.this); }

        /** What is saved in this phone and NSS can use: "f" fingerprint, "v" face, "fv" both, "" nothing. */
        @JavascriptInterface
        public String bioKinds() { return Biometric.kinds(MainActivity.this); }

        /** Turns fingerprint unlock on for this vault key. The answer arrives in window.nssBio({op:"enable",ok,...}). */
        @JavascriptInterface
        public void bioEnable(final String vaultKeyB64, final String title, final String subtitle, final String cancel) {
            runOnUiThread(new Runnable() {
                public void run() {
                    try {
                        Biometric.enable(MainActivity.this, vaultKeyB64, new String[]{title, subtitle, cancel}, bioResult);
                    } catch (Throwable t) {
                        bioResult.done("{\"op\":\"enable\",\"ok\":false,\"error\":\"failed\"}");
                    }
                }
            });
        }

        /** Asks for a fingerprint. The answer arrives in window.nssBio({op:"unlock",ok,secret|error}). */
        @JavascriptInterface
        public void bioUnlock(final String title, final String subtitle, final String cancel) {
            runOnUiThread(new Runnable() {
                public void run() {
                    try {
                        Biometric.unlock(MainActivity.this, new String[]{title, subtitle, cancel}, bioResult);
                    } catch (Throwable t) {
                        bioResult.done("{\"op\":\"unlock\",\"ok\":false,\"error\":\"failed\"}");
                    }
                }
            });
        }

        // ---- Google Drive (see Drive.java): op is connect, forget, find, stamp, read, write, create, delete or revoke
        /** Name of the connected Google account, or "". */
        @JavascriptInterface
        public String driveAccount() { return drive.account(); }

        /** The answer arrives in window.nssDrive({id: key, ok, value | error}). */
        @JavascriptInterface
        public void drive(String op, String id, String text, int key) { drive.run(op, id, text, key); }

        /** The number of the last release on GitHub. The answer arrives in window.nssDrive({id: key, ok, value | error}). */
        @JavascriptInterface
        public void news(int key) { News.latest(key, page); }

        /** Has this GitHub user starred the project? The answer arrives like the one of news: "yes" or "no". */
        @JavascriptInterface
        public void starred(int key, String user) { News.starred(key, user, page); }

        /** Opens the donation page in the browser: PayPal, nothing else. */
        @JavascriptInterface
        public void openPayPal(String url) {
            if (url == null || !(url.startsWith("https://paypal.me/") || url.startsWith("https://www.paypal.com/"))) return;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (ActivityNotFoundException ignored) { }
        }

        /** The project on GitHub, in the browser. Nothing else can be opened this way. */
        @JavascriptInterface
        public void openGitHub(String url) {
            if (url == null || !url.startsWith("https://github.com/ddoc36/nonnas_secret_sauce")) return;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (ActivityNotFoundException ignored) { }
        }

        @android.webkit.JavascriptInterface
        public void openReleases() {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(News.PAGE)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (ActivityNotFoundException ignored) { }
        }

        @JavascriptInterface
        public String bioMode() { return Biometric.mode(MainActivity.this); }

        @JavascriptInterface
        public String bioQuickStatus() { return Biometric.quickStatus(MainActivity.this); }

        /** Turns quick unlock (face too) on. The answer arrives in window.nssBio({op:"enable",ok,...}). */
        @JavascriptInterface
        public void bioEnableQuick(final String vaultKeyB64, final String title, final String subtitle, final String cancel) {
            runOnUiThread(new Runnable() {
                public void run() {
                    try {
                        Biometric.enableQuick(MainActivity.this, vaultKeyB64, new String[]{title, subtitle, cancel}, bioResult);
                    } catch (Throwable t) {
                        bioResult.done("{\"op\":\"enable\",\"ok\":false,\"error\":\"failed\"}");
                    }
                }
            });
        }

        @JavascriptInterface
        public void bioDisable() { Biometric.disable(MainActivity.this); }

        /** "on", "off" or "unsupported" (Android before 8). */
        @JavascriptInterface
        public String autofillStatus() { return AutofillSupport.status(MainActivity.this); }

        /** The browsers on this phone, and whether each one lets NSS fill in. */
        @JavascriptInterface
        public String browsers() { return AutofillSupport.browsers(MainActivity.this); }

        @JavascriptInterface
        public void openBrowser(final String id) {
            runOnUiThread(new Runnable() {
                public void run() { AutofillSupport.openBrowser(MainActivity.this, id); }
            });
        }

        @JavascriptInterface
        public void openAutofillSettings() {
            runOnUiThread(new Runnable() {
                public void run() {
                    try {
                        startActivity(AutofillSupport.settingsIntent(MainActivity.this));
                    } catch (Throwable e) {
                        try { startActivity(new Intent(android.provider.Settings.ACTION_SETTINGS)); } catch (Throwable ignored) { }
                    }
                }
            });
        }

        /** Copies text to the clipboard, marked as sensitive so Android hides the preview (Android 13+). */
        @JavascriptInterface
        public void copy(final String text) {
            runOnUiThread(new Runnable() {
                public void run() {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    ClipData clip = ClipData.newPlainText(CLIP_LABEL, text);
                    try {
                        ClipDescription d = clip.getDescription();
                        Class<?> bundleClass = Class.forName("android.os.PersistableBundle");
                        Object bundle = bundleClass.newInstance();
                        bundleClass.getMethod("putBoolean", String.class, boolean.class)
                                .invoke(bundle, "android.content.extra.IS_SENSITIVE", true);
                        d.getClass().getMethod("setExtras", bundleClass).invoke(d, bundle);
                    } catch (Throwable ignored) { }
                    cm.setPrimaryClip(clip);
                }
            });
        }

        /** Empties the clipboard if it still holds what this app put there. */
        @JavascriptInterface
        public void clear() {
            runOnUiThread(new Runnable() {
                public void run() {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    try {
                        ClipDescription d = cm.getPrimaryClipDescription();
                        if (d == null || !CLIP_LABEL.contentEquals(d.getLabel() == null ? "" : d.getLabel())) return;
                        try {
                            cm.getClass().getMethod("clearPrimaryClip").invoke(cm);     // Android 9+
                        } catch (Throwable t) {
                            cm.setPrimaryClip(ClipData.newPlainText("", ""));
                        }
                    } catch (Throwable ignored) { }       // Android may not let an app in the background touch the clipboard
                }
            });
        }

        /** Asks the user where to save the exported file. */
        @JavascriptInterface
        public void saveFile(final String name, final String text) {
            runOnUiThread(new Runnable() {
                public void run() {
                    pendingSave = text.getBytes(Charset.forName("UTF-8"));
                    Intent save = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                    save.addCategory(Intent.CATEGORY_OPENABLE);
                    save.setType("application/json");
                    save.putExtra(Intent.EXTRA_TITLE, name);
                    try {
                        startActivityForResult(save, REQ_SAVE);
                    } catch (ActivityNotFoundException e) {
                        pendingSave = null;
                        notifySaved(false);
                    }
                }
            });
        }

        /** Opens an otpauth:// link: Android shows its list of Authenticator apps, every time. Returns false if there is none. */
        @JavascriptInterface
        public boolean openUri(String uri) {
            if (uri == null || !uri.startsWith("otpauth://")) return false;
            try {
                Intent view = new Intent(Intent.ACTION_VIEW, Uri.parse(uri));
                view.addCategory(Intent.CATEGORY_BROWSABLE);
                // Open the Authenticator as its own task, so it shows up as a separate card in Android's recent apps
                // and the user can switch between it and this app instead of having to press Back.
                view.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                if (getPackageManager().queryIntentActivities(view, PackageManager.MATCH_DEFAULT_ONLY).isEmpty()) return false;
                Intent list = Intent.createChooser(view, null);
                list.putExtra("android.intent.extra.AUTO_LAUNCH_SINGLE_CHOICE", false);
                startActivity(list);
                return true;
            } catch (ActivityNotFoundException e) {
                return false;
            }
        }

        /** Prints a few lines with Android's own print window. Nothing is saved. Returns false if this Android cannot print. */
        @JavascriptInterface
        public boolean print(final String title, final String text) {
            if (!getPackageManager().hasSystemFeature("android.software.print")) return false;
            runOnUiThread(new Runnable() {
                public void run() {
                    if (paper != null) paper.destroy();
                    paper = new WebView(MainActivity.this);          // JavaScript is off here, and there is nothing to load
                    paper.setWebViewClient(new WebViewClient() {
                        private boolean sent;
                        @Override
                        public void onPageFinished(WebView view, String url) {
                            PrintManager printer = (PrintManager) getSystemService(Context.PRINT_SERVICE);
                            if (sent || printer == null || isFinishing()) return;
                            sent = true;
                            printer.print("NSS", view.createPrintDocumentAdapter("NSS"), null);
                        }
                    });
                    paper.loadDataWithBaseURL(null, "<!doctype html><meta charset=utf-8><h1 style='font:bold 18pt sans-serif'>" + TextUtils.htmlEncode(title)
                            + "</h1><pre style='font:12pt/2 monospace'>" + TextUtils.htmlEncode(text) + "</pre>", "text/html", "UTF-8", null);
                }
            });
            return true;
        }
    }

    private final Biometric.Result bioResult = new Biometric.Result() {
        public void done(final String json) {
            runOnUiThread(new Runnable() {
                public void run() { if (web != null) web.evaluateJavascript("window.nssBio && window.nssBio(" + json + ")", null); }
            });
        }
    };

    private void notifySaved(boolean ok) {
        web.evaluateJavascript("window.dnmSaved && window.dnmSaved(" + ok + ")", null);
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == REQ_OPEN && chooser != null) {
            Uri[] picked = (result == RESULT_OK && data != null && data.getData() != null) ? new Uri[]{data.getData()} : null;
            chooser.onReceiveValue(picked);
            chooser = null;
        } else if (request == REQ_ACCOUNT) {
            drive.chosen(result, data);
        } else if (request == REQ_SAVE) {
            byte[] bytes = pendingSave;
            pendingSave = null;
            if (result != RESULT_OK || data == null || data.getData() == null || bytes == null) return;   // cancelled
            boolean ok = false;
            try {
                OutputStream out = getContentResolver().openOutputStream(data.getData(), "wt");
                if (out != null) {
                    try { out.write(bytes); ok = true; } finally { out.close(); }
                }
            } catch (IOException e) {
                ok = false;
            }
            notifySaved(ok);
        }
    }

    /** Tells the page that NSS left the screen or came back ("Lock when I leave the app"). */
    private void tellAway(boolean gone) {
        if (web != null) web.evaluateJavascript("window.nssAway && window.nssAway(" + gone + ")", null);
    }

    @Override
    protected void onStop() { super.onStop(); tellAway(true); }

    @Override
    protected void onStart() { super.onStart(); tellAway(false); }

    /** Back from a window of Android or of Chrome: the switches in Settings may have changed. */
    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.evaluateJavascript("window.nssResumed && window.nssResumed()", null);
    }

    /** Back closes an open window of the page, or goes back to the pantry; otherwise the app closes (the unlocked vault is forgotten). */
    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.nssBack && window.nssBack()",
                new ValueCallback<String>() {
                    public void onReceiveValue(String value) {
                        if (!"true".equals(value)) MainActivity.super.onBackPressed();
                    }
                });
    }

    @Override
    protected void onDestroy() {
        drive.close();
        if (web != null) web.destroy();
        web = null;
        if (paper != null) paper.destroy();
        paper = null;
        super.onDestroy();
    }
}
