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
import android.service.autofill.FillRequest;
import android.service.autofill.FillResponse;
import android.service.autofill.SaveInfo;
import android.widget.RemoteViews;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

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

    /** What was found on a page: the website and the fields. passId is null on a page that asks only for the name (the password comes on the next one). */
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
        if (passAt < 0) {
            for (AssistStructure.ViewNode n : inputs) if (isUserName(n)) { p.userId = n.getAutofillId(); p.userText = text(n); return p; }
            return null;
        }
        p.passId = inputs.get(passAt).getAutofillId();
        for (AssistStructure.ViewNode n : inputs) {           // old, new, new again: the last one that was typed is the password from now on
            if (isPassword(n) && text(n).length() > 0) p.passText = text(n);
        }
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
        if (hints != null) for (String h : hints) if (h != null && h.toLowerCase(Locale.ROOT).contains("password")) return !isNamed(n);
        return false;
    }

    /**
     * Some websites write autocomplete="new-password" on the box of the email, only to stop the suggestions. Taken for a password, it would make
     * Android ask to save as soon as the email is typed. A password made visible by the website's own eye is a text box too: it stays a password.
     */
    private static boolean isNamed(AssistStructure.ViewNode n) {
        String type = htmlType(n);
        if (type != null && type.matches("email|tel|number|search")) return true;
        android.view.ViewStructure.HtmlInfo h = n.getHtmlInfo();
        if (h != null && h.getAttributes() != null) for (android.util.Pair<String, String> a : h.getAttributes()) {
            if (a.first != null && a.second != null && a.first.toLowerCase(Locale.ROOT).matches("name|id") && a.second.toLowerCase(Locale.ROOT).matches(".*(pass|pwd).*")) return false;
        }
        return isUserName(n);
    }

    /** A box for the name or the email, on a page without a password. A search box or a comment does not count. */
    private static boolean isUserName(AssistStructure.ViewNode n) {
        if ("email".equals(htmlType(n))) return true;
        android.view.ViewStructure.HtmlInfo h = n.getHtmlInfo();
        if (h == null || h.getAttributes() == null) return false;
        for (android.util.Pair<String, String> a : h.getAttributes()) {
            if (a.first == null || a.second == null || !a.first.toLowerCase(Locale.ROOT).matches("autocomplete|name|id")) continue;
            if (a.second.toLowerCase(Locale.ROOT).matches(".*(user|email|login|identifier).*")) return true;
        }
        return false;
    }

    /**
     * The login to save, from all the pages of this visit (the newest is the last). The password can be on a page before the last
     * one, because the website has already moved on; the name can be on the page before the password. Only from the same website.
     */
    static Page typed(List<android.service.autofill.FillContext> contexts, String ownPackage) {
        if (contexts == null) return null;
        Page found = null;
        for (int i = contexts.size() - 1; i >= 0; i--) {
            Page p = parse(contexts.get(i).getStructure(), ownPackage);
            if (p == null) continue;
            if (found == null) { if (p.passText.length() > 0) found = p; }
            else if (p.domain.equals(found.domain) && p.userText.length() > 0) found.userText = p.userText;
            if (found != null && found.userText.length() > 0) return found;
        }
        return found;
    }

    private static String text(AssistStructure.ViewNode n) {
        AutofillValue v = n.getAutofillValue();
        return v != null && v.isText() ? v.getTextValue().toString() : "";
    }

    // ---------------------------------------------------------------- answering
    private static int res(Context c, String type, String name) { return c.getResources().getIdentifier(name, type, c.getPackageName()); }

    private static String title() { return "it".equals(Locale.getDefault().getLanguage()) ? "Compila con NSS" : "Fill with NSS"; }

    /** The box under the field, light or dark as NSS is. */
    private static RemoteViews row(Context c, String domain) {
        RemoteViews rv = new RemoteViews(c.getPackageName(), res(c, "layout", "af_item"));
        rv.setTextViewText(res(c, "id", "af_title"), title());
        rv.setTextViewText(res(c, "id", "af_text"), domain);
        rv.setImageViewResource(res(c, "id", "af_way"), res(c, "drawable", Biometric.mode(c).isEmpty() ? "af_lock" : "af_finger"));
        boolean light = MainActivity.light(c);
        rv.setInt(res(c, "id", "af_root"), "setBackgroundColor", light ? 0xFFFFFFFF : 0xFF161616);
        rv.setTextColor(res(c, "id", "af_title"), light ? 0xFF1D1A18 : 0xFFF4F4F2);
        rv.setTextColor(res(c, "id", "af_text"), light ? 0xFF5F5751 : 0xFFC4C4C0);
        rv.setInt(res(c, "id", "af_way"), "setColorFilter", light ? 0xFFB02E1B : 0xFFFF8D78);
        return rv;
    }

    private static Intent window(Context c, String mode, Page p) {
        Intent i = new Intent(c, AutofillActivity.class);
        i.putExtra(EXTRA_MODE, mode);
        i.putExtra(EXTRA_DOMAIN, p.domain);
        i.putExtra(EXTRA_APP, appLabel(c, p.app));
        i.putExtra(EXTRA_PASS_ID, (Parcelable) p.passId);
        if (p.userId != null) i.putExtra(EXTRA_USER_ID, (Parcelable) p.userId);
        return i;
    }

    private static IntentSender intent(Context c, String mode, Page p) {
        int flags = PendingIntent.FLAG_CANCEL_CURRENT | (Build.VERSION.SDK_INT >= 31 ? FLAG_MUTABLE : 0);
        return PendingIntent.getActivity(c, ++counter, window(c, mode, p), flags).getIntentSender();
    }

    /**
     * "Tap to fill with NSS": no login is shown or sent until the person unlocks NSS and picks one. It is one suggestion without values, locked:
     * Android asks NSS for them after the tap, and fills them in at once. It stands above the keyboard where the keyboard has a place for it
     * (Android 11+), otherwise under the field. No filter: it stays even if the field already has some text.
     */
    static FillResponse authResponse(Context c, Page p, FillRequest request) {
        RemoteViews box = row(c, p.domain);
        Dataset.Builder d = new Dataset.Builder(box);
        if (Build.VERSION.SDK_INT < 30 || !inline(c, p, request, d, box)) {
            if (p.userId != null) d.setValue(p.userId, null, (Pattern) null, box);
            d.setValue(p.passId, null, (Pattern) null, box);
        }
        d.setAuthentication(intent(c, "fill", p));
        return new FillResponse.Builder().addDataset(d.build()).setSaveInfo(saveInfo(p)).build();
    }

    private static boolean inline(Context c, Page p, FillRequest request, Dataset.Builder d, RemoteViews box) {
        android.service.autofill.InlinePresentation chip;
        try { chip = InlineSupport.chip(c, request, title(), p.domain); } catch (Throwable t) { return false; }
        if (chip == null) return false;
        if (p.userId != null) InlineSupport.field(d, p.userId, box, chip);
        InlineSupport.field(d, p.passId, box, chip);
        return true;
    }

    /**
     * A page with only the name: nothing to fill in or to ask, but Android keeps the name for the page with the password.
     * The flag already tells Android not to ask here; the check that never passes makes it certain, whatever the maker of the phone changed.
     */
    static FillResponse nameOnly(Page p) {
        if (Build.VERSION.SDK_INT < 29) return null;
        return new FillResponse.Builder().setSaveInfo(new SaveInfo.Builder(SaveInfo.SAVE_DATA_TYPE_USERNAME, new AutofillId[]{p.userId})
                .setFlags(SaveInfo.FLAG_DELAY_SAVE)
                .setValidator(new android.service.autofill.RegexValidator(p.userId, Pattern.compile("(?!)"))).build()).build();
    }

    private static SaveInfo saveInfo(Page p) {
        SaveInfo.Builder sb = new SaveInfo.Builder(SaveInfo.SAVE_DATA_TYPE_PASSWORD, new AutofillId[]{p.passId});
        if (p.userId != null) sb.setOptionalIds(new AutofillId[]{p.userId});
        sb.setDescription(p.domain);                         // under "Save to NSS?", so it is clear which login it is
        sb.setFlags(SaveInfo.FLAG_SAVE_ON_ALL_VIEWS_INVISIBLE);
        return sb.build();
    }

    /** The intent that opens NSS to confirm a login that Android just offered to save. */
    static IntentSender saveIntent(Context c, Page p) {
        return intent(c, "save", p);
    }

    /** The same, opened by the service itself. In a task of its own (no affinity in the manifest), or NSS's main screen would come up behind it. */
    static void openSave(Context c, Page p) {
        c.startActivity(window(c, "save", p).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_MULTIPLE_TASK));
    }

    /** The answer given back to the browser after the person picked a login in NSS: Android fills it in without another tap. */
    static Intent resultFor(Context c, Intent request, String user, String pass) {
        AutofillId passId = request.getParcelableExtra(EXTRA_PASS_ID);
        AutofillId userId = request.getParcelableExtra(EXTRA_USER_ID);
        if (passId == null) return null;
        Dataset.Builder d = new Dataset.Builder(row(c, request.getStringExtra(EXTRA_DOMAIN)));
        if (userId != null && user != null && user.length() > 0) d.setValue(userId, AutofillValue.forText(user));
        d.setValue(passId, AutofillValue.forText(pass));
        return new Intent().putExtra(RESULT_KEY, (Parcelable) d.build());       // corrected by hand later: Android offers to save that too (authResponse)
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
            android.view.autofill.AutofillManager m = c.getSystemService(android.view.autofill.AutofillManager.class);
            if (m == null || !m.isAutofillSupported()) return "unsupported";
            if (m.hasEnabledAutofillServices()) return "on";
        } catch (Throwable t) { /* ask the settings instead */ }
        try {
            String v = Settings.Secure.getString(c.getContentResolver(), "autofill_service");
            return v != null && v.startsWith(c.getPackageName() + "/") ? "on" : "off";
        } catch (Throwable t) {
            return "unsupported";
        }
    }

    /** Common browsers, in case one of them does not call itself a browser. */
    private static final String[] KNOWN_BROWSERS = {"com.android.chrome", "com.brave.browser", "org.mozilla.firefox", "org.mozilla.focus", "com.microsoft.emmx",
            "com.opera.browser", "com.sec.android.app.sbrowser", "com.duckduckgo.mobile.android", "com.vivaldi.browser", "com.kiwibrowser.browser"};

    /** The browsers on this phone: [{"id", "name", "icon": a small PNG, "nss": "on", "off" or ""}]. */
    static String browsers(Context c) {
        android.content.pm.PackageManager pm = c.getPackageManager();
        org.json.JSONArray list = new org.json.JSONArray();
        java.util.HashSet<String> seen = new java.util.HashSet<String>();
        // a site nobody owns: an app that opens only its own pages (a phone operator's, say) does not answer
        Intent web = new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://example.invalid/")).addCategory(Intent.CATEGORY_BROWSABLE);
        java.util.HashSet<String> real = new java.util.HashSet<String>(java.util.Arrays.asList(KNOWN_BROWSERS));
        try {
            // and among those, only the apps that call themselves browsers: a wallet with its own web view is not one
            Intent app = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_APP_BROWSER);
            for (android.content.pm.ResolveInfo r : pm.queryIntentActivities(app, android.content.pm.PackageManager.MATCH_ALL))
                real.add(r.activityInfo.packageName);
            for (android.content.pm.ResolveInfo r : pm.queryIntentActivities(web, android.content.pm.PackageManager.MATCH_ALL)) {
                String id = r.activityInfo.packageName;
                if (id.equals(c.getPackageName()) || !real.contains(id) || !seen.add(id)) continue;
                list.put(new org.json.JSONObject().put("id", id).put("name", String.valueOf(r.activityInfo.applicationInfo.loadLabel(pm))).put("icon", iconOf(r.activityInfo.applicationInfo, pm)).put("nss", browserUses(c, id)));
            }
        } catch (Throwable t) { /* the list stays as it is */ }
        return list.toString();
    }

    /** The icon of an app as the phone shows it, as a data URL; "" if it cannot be drawn. */
    private static String iconOf(android.content.pm.ApplicationInfo app, android.content.pm.PackageManager pm) {
        try {
            android.graphics.drawable.Drawable d = app.loadIcon(pm);
            android.graphics.Bitmap b = android.graphics.Bitmap.createBitmap(96, 96, android.graphics.Bitmap.Config.ARGB_8888);
            d.setBounds(0, 0, 96, 96);
            d.draw(new android.graphics.Canvas(b));
            java.io.ByteArrayOutputStream png = new java.io.ByteArrayOutputStream();
            b.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, png);
            b.recycle();
            return "data:image/png;base64," + android.util.Base64.encodeToString(png.toByteArray(), android.util.Base64.NO_WRAP);
        } catch (Throwable t) {
            return "";
        }
    }

    /** Chrome and some browsers made from it have a switch of their own: "on" if they ask the phone's service (NSS), "off" if not, "" if unknown. */
    private static String browserUses(Context c, String id) {
        android.database.Cursor q = null;
        try {
            q = c.getContentResolver().query(android.net.Uri.parse("content://" + id + ".AutofillThirdPartyModeContentProvider/autofill_third_party_mode"),
                    new String[]{"autofill_third_party_state"}, null, null, null);
            if (q == null || !q.moveToFirst()) return "";
            return q.getInt(q.getColumnIndexOrThrow("autofill_third_party_state")) == 1 ? "on" : "off";
        } catch (Throwable t) {                               // a browser that does not say
            return "";
        } finally {
            if (q != null) q.close();
        }
    }

    /** Opens the settings of a browser; the browser itself if it has no way to them. */
    static void openBrowser(Context c, String id) {
        Intent settings = new Intent("android.intent.action.APPLICATION_PREFERENCES").addCategory(Intent.CATEGORY_DEFAULT)
                .addCategory("android.intent.category.APP_BROWSER").addCategory("android.intent.category.PREFERENCE").setPackage(id).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);   // in the browser's own window: NSS stays NSS
        try { c.startActivity(settings); return; } catch (Throwable ignored) { }
        try { c.startActivity(new Intent("android.intent.action.APPLICATION_PREFERENCES").setPackage(id).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return; } catch (Throwable ignored) { }
        try { c.startActivity(c.getPackageManager().getLaunchIntentForPackage(id)); } catch (Throwable ignored) { }
    }

    /**
     * Android's list of autofill services. Asked for NSS when NSS is already chosen, Android closes it at once and the tap does nothing:
     * then it is asked for a name that no app has, and the list opens.
     */
    static Intent settingsIntent(Context c) {
        String who = "on".equals(status(c)) ? "none.invalid" : c.getPackageName();
        return new Intent("android.settings.REQUEST_SET_AUTOFILL_SERVICE", android.net.Uri.parse("package:" + who));
    }
}
