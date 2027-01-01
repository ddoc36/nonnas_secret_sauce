package app.dnmvault;

import android.content.Intent;
import android.os.Build;

/**
 * The same NSS page, opened by Android's autofill for one job ("fill" or "save"), see-through: the website stays visible behind the
 * fingerprint window and the list of logins (theme AutofillTheme, class "over" of the page). It is not exported: only the system,
 * through a PendingIntent that NSS itself created, can start it, so no other app can set its mode or website.
 */
public class AutofillActivity extends MainActivity {
    @Override
    String autofillContextJson() {
        String mode = getIntent().getStringExtra(AutofillSupport.EXTRA_MODE);
        String domain = getIntent().getStringExtra(AutofillSupport.EXTRA_DOMAIN);
        if (mode == null || domain == null || Build.VERSION.SDK_INT < 28) return "";
        String app = getIntent().getStringExtra(AutofillSupport.EXTRA_APP);
        return "{\"mode\":" + quote(mode) + ",\"domain\":" + quote(domain) + ",\"app\":" + quote(app == null ? "" : app) + "}";
    }

    @Override
    int pageColor() { return 0; }

    @Override
    int navColor() { return light(this) ? 0xFFFFFFFF : 0xFF161616; }

    @Override
    boolean deliverFill(String user, String pass) {
        if (!"fill".equals(getIntent().getStringExtra(AutofillSupport.EXTRA_MODE))) return false;
        Intent out = AutofillSupport.resultFor(this, getIntent(), user, pass);
        if (out == null) return false;
        setResult(RESULT_OK, out);
        finish();
        return true;
    }

    @Override
    void finishAutofill() {
        finish();
    }

    private static String quote(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 0x20) b.append(' ');
            else b.append(c);
        }
        return b.append('"').toString();
    }
}
