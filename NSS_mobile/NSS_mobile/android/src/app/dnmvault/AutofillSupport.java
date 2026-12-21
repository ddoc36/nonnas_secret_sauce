package app.dnmvault;

import android.app.PendingIntent;
import android.app.assist.AssistStructure;
import android.content.Context;
import android.content.Intent;
import android.content.IntentSender;
import android.os.Build;
import android.os.Parcelable;
import android.provider.Settings;
import android.text.InputType;
import android.view.View;
import android.view.autofill.AutofillId;
import android.view.autofill.AutofillValue;
import android.service.autofill.Dataset;
import android.service.autofill.FillResponse;
import android.service.autofill.SaveInfo;
import android.widget.RemoteViews;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Everything that touches Android's autofill classes (Android 8+) lives here, so older phones never load them. */
final class AutofillSupport {
    static final String EXTRA_MODE = "nss.mode";            // "fill" or "save"
    static final String EXTRA_DOMAIN = "nss.domain";
    static final String EXTRA_PASS_ID = "nss.passId";
    static final String EXTRA_USER_ID = "nss.userId";
    static final String EXTRA_APP = "nss.app";

    /**
     * Only these browsers are answered. Any app can put a "web domain" on its own text fields, so without this list a
     * malicious app could pretend to be github.com and receive the GitHub password (found in the security test).
     * A browser that is not listed simply gets no NSS suggestion.
     */
    static final java.util.Set<String> BROWSERS = new java.util.HashSet<String>(java.util.Arrays.asList(
            "com.android.chrome", "com.chrome.beta", "com.chrome.dev", "com.chrome.canary", "org.chromium.chrome",
            "org.mozilla.firefox", "org.mozilla.firefox_beta", "org.mozilla.fenix", "org.mozilla.focus", "org.mozilla.klar",
            "org.mozilla.fennec_fdroid", "io.github.forkmaintainers.iceraven", "org.torproject.torbrowser",
            "com.microsoft.emmx", "com.microsoft.emmx.beta", "com.brave.browser", "com.brave.browser_beta",
            "com.sec.android.app.sbrowser", "com.sec.android.app.sbrowser.beta", "com.opera.browser", "com.opera.browser.beta",
            "com.opera.mini.native", "com.opera.gx", "com.duckduckgo.mobile.android", "com.vivaldi.browser",
            "com.kiwibrowser.browser", "com.ecosia.android", "app.vanadium.browser", "com.yandex.browser",
            "com.mi.globalbrowser", "com.huawei.browser", "com.google.android.apps.chrome"));
    static final String RESULT_KEY = "android.view.autofill.extra.AUTHENTICATION_RESULT";
    private static final int FLAG_MUTABLE = 0x02000000;     // PendingIntent.FLAG_MUTABLE (Android 12+); the system adds extras to it
    private static int counter = 0;

    private AutofillSupport() { }

    /** What was found on a page: the website and the fields. Only a page with a password field and an https address counts. */
    static final class Page {
        String domain, app = "";
        AutofillId passId, userId;
        String userText = "", passText = "";
    }

    // ---------------------------------------------------------------- reading the page
    static Page parse(AssistStructure s, String ownPackage) {
        if (Build.VERSION.SDK_INT < 28) return null;          // before Android 9 the address scheme (https) is not reported: do nothing
        android.content.ComponentName who = s.getActivityComponent();
        if (who == null || !BROWSERS.contains(who.getPackageName()) || who.getPackageName().equals(ownPackage)) return null;
        Page p = new Page();
        p.app = who.getPackageName();
        List<AssistStructure.ViewNode> inputs = new ArrayList<AssistStructure.ViewNode>();
        String[] web = new String[2];                          // {domain, scheme}
        for (int i = 0; i < s.getWindowNodeCount(); i++) {
            walk(s.getWindowNodeAt(i).getRootViewNode(), inputs, web);
        }
        if (web[0] == null || !"https".equals(web[1])) return null;
        p.domain = web[0].toLowerCase(Locale.ROOT);
        int passAt = -1;
        for (int i = 0; i < inputs.size(); i++) if (isPassword(inputs.get(i))) { passAt = i; break; }
        if (passAt < 0) return null;
        AssistStructure.ViewNode pn = inputs.get(passAt);
        p.passId = pn.getAutofillId();
        p.passText = text(pn);
        for (int i = passAt - 1; i >= 0; i--) {               // the field just before the password is the username / email
            AssistStructure.ViewNode n = inputs.get(i);
            if (!isPassword(n)) { p.userId = n.getAutofillId(); p.userText = text(n); break; }
        }
        return p;
    }

    private static void walk(AssistStructure.ViewNode n, List<AssistStructure.ViewNode> inputs, String[] web) {
        if (n == null) return;
        if (web[0] == null && n.getWebDomain() != null && n.getWebDomain().length() > 0) {
            web[0] = n.getWebDomain();
            web[1] = n.getWebScheme();
        }
        if (n.getAutofillId() != null && n.getAutofillType() == View.AUTOFILL_TYPE_TEXT && isTextField(n)) inputs.add(n);
        for (int i = 0; i < n.getChildCount(); i++) walk(n.getChildAt(i), inputs, web);
    }

    private static boolean isTextField(AssistStructure.ViewNode n) {
        if ((n.getInputType() & InputType.TYPE_MASK_CLASS) == InputType.TYPE_CLASS_TEXT) return true;
        String type = htmlType(n);
        return type != null;
    }

    private static String htmlType(AssistStructure.ViewNode n) {
        android.view.ViewStructure.HtmlInfo h = n.getHtmlInfo();
        if (h == null || h.getAttributes() == null) return null;
        for (android.util.Pair<String, String> a : h.getAttributes()) {
            if ("type".equalsIgnoreCase(a.first) && a.second != null) return a.second.toLowerCase(Locale.ROOT);
        }
        return null;
    }

    private static boolean isPassword(AssistStructure.ViewNode n) {
        int v = n.getInputType() & (InputType.TYPE_MASK_CLASS | InputType.TYPE_MASK_VARIATION);
        if (v == (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD)
                || v == (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD)
                || v == (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD)) return true;
        if ("password".equals(htmlType(n))) return true;
        String[] hints = n.getAutofillHints();
        if (hints != null) for (String h : hints) if (h != null && h.toLowerCase(Locale.ROOT).contains("password")) return true;
        return false;
    }

    private static String text(AssistStructure.ViewNode n) {
        AutofillValue v = n.getAutofillValue();
        return v != null && v.isText() ? v.getTextValue().toString() : "";
    }

    // ---------------------------------------------------------------- answering
    private static RemoteViews row(Context c, String text) {
        RemoteViews rv = new RemoteViews(c.getPackageName(), c.getResources().getIdentifier("af_item", "layout", c.getPackageName()));
        rv.setTextViewText(c.getResources().getIdentifier("af_text", "id", c.getPackageName()), text);
        return rv;
    }

    private static IntentSender intent(Context c, String mode, Page p) {
        Intent i = new Intent(c, AutofillActivity.class);
        i.putExtra(EXTRA_MODE, mode);
        i.putExtra(EXTRA_DOMAIN, p.domain);
        i.putExtra(EXTRA_APP, appLabel(c, p.app));
        i.putExtra(EXTRA_PASS_ID, (Parcelable) p.passId);
        if (p.userId != null) i.putExtra(EXTRA_USER_ID, (Parcelable) p.userId);
        int flags = PendingIntent.FLAG_CANCEL_CURRENT | (Build.VERSION.SDK_INT >= 31 ? FLAG_MUTABLE : 0);
        return PendingIntent.getActivity(c, ++counter, i, flags).getIntentSender();
    }

    /** "Tap to fill with NSS": no login is shown or sent until the person unlocks NSS and picks one. */
    static FillResponse authResponse(Context c, Page p) {
        AutofillId[] ids = p.userId == null ? new AutofillId[]{p.passId} : new AutofillId[]{p.userId, p.passId};
        FillResponse.Builder b = new FillResponse.Builder();
        boolean it = "it".equals(Locale.getDefault().getLanguage());
        String label = (Biometric.enabled(c) ? "\uD83D\uDC46 " : "\uD83D\uDD10 ") + (it ? "Compila con NSS \u00B7 " : "Fill with NSS \u00B7 ") + p.domain;
        b.setAuthentication(ids, intent(c, "fill", p), row(c, label));
        b.setSaveInfo(saveInfo(p));
        return b.build();
    }

    static SaveInfo saveInfo(Page p) {
        SaveInfo.Builder sb = new SaveInfo.Builder(SaveInfo.SAVE_DATA_TYPE_PASSWORD, new AutofillId[]{p.passId});
        if (p.userId != null) sb.setOptionalIds(new AutofillId[]{p.userId});
        sb.setFlags(SaveInfo.FLAG_SAVE_ON_ALL_VIEWS_INVISIBLE);
        return sb.build();
    }

    /** The intent that opens NSS to confirm a login that Android just offered to save. */
    static IntentSender saveIntent(Context c, Page p) {
        return intent(c, "save", p);
    }

    /** The answer given back to the browser after the person picked a login in NSS. */
    static Intent resultFor(Context c, Intent request, String user, String pass) {
        AutofillId passId = request.getParcelableExtra(EXTRA_PASS_ID);
        AutofillId userId = request.getParcelableExtra(EXTRA_USER_ID);
        if (passId == null) return null;
        Dataset.Builder d = new Dataset.Builder(row(c, "NSS"));
        if (userId != null && user != null && user.length() > 0) d.setValue(userId, AutofillValue.forText(user));
        d.setValue(passId, AutofillValue.forText(pass));
        FillResponse r = new FillResponse.Builder().addDataset(d.build()).build();
        return new Intent().putExtra(RESULT_KEY, (Parcelable) r);
    }

    /** The name of the browser shown to the person ("Chrome"), so they can see who is asking. */
    static String appLabel(Context c, String pkg) {
        try {
            android.content.pm.PackageManager pm = c.getPackageManager();
            return pm.getApplicationLabel(pm.getApplicationInfo(pkg, 0)).toString();
        } catch (Throwable t) {
            return pkg;
        }
    }

    // ---------------------------------------------------------------- settings
    /** "on" if NSS is the selected autofill service, "off" if not, "unsupported" before Android 8. */
    static String status(Context c) {
        if (Build.VERSION.SDK_INT < 26) return "unsupported";
        try {
            String v = Settings.Secure.getString(c.getContentResolver(), "autofill_service");
            return v != null && v.startsWith(c.getPackageName() + "/") ? "on" : "off";
        } catch (Throwable t) {
            return "unsupported";
        }
    }

    static Intent settingsIntent(Context c) {
        return new Intent("android.settings.REQUEST_SET_AUTOFILL_SERVICE", android.net.Uri.parse("package:" + c.getPackageName()));
    }
}
