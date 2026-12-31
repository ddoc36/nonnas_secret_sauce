package app.dnmvault;

import android.app.assist.AssistStructure;
import android.os.Build;
import android.os.CancellationSignal;
import android.service.autofill.AutofillService;
import android.service.autofill.FillCallback;
import android.service.autofill.FillContext;
import android.service.autofill.FillRequest;
import android.service.autofill.SaveCallback;
import android.service.autofill.SaveRequest;

import java.util.List;

/**
 * Lets NSS fill and save logins in the phone's browser.
 *
 * Rules that keep it safe:
 *  - it only reacts to web pages opened over https that ask for a login (never to other apps);
 *  - it never reads the vault: on a fill request it only answers "tap to unlock NSS"; the logins are shown by NSS, in a sheet over the browser,
 *    after the Master Password and Authenticator code, and ONE login goes back to the browser only after a tap;
 *  - a login to save is kept in memory for a few minutes, never on disk, and is stored only after the person confirms in NSS.
 */
public class NssAutofillService extends AutofillService {

    @Override
    public void onFillRequest(FillRequest request, CancellationSignal cancel, FillCallback callback) {
        try {
            AutofillSupport.Page p = pageOf(request.getFillContexts());
            if (p == null || p.domain.equals("appassets.androidplatform.net")) { callback.onSuccess(null); return; }
            callback.onSuccess(p.passId == null ? AutofillSupport.nameOnly(p) : AutofillSupport.authResponse(this, p, request));
        } catch (Throwable t) {
            callback.onSuccess(null);                       // never break the browser's form because of us
        }
    }

    @Override
    public void onSaveRequest(SaveRequest request, SaveCallback callback) {
        try {
            AutofillSupport.Page p = AutofillSupport.typed(request.getFillContexts(), getPackageName());
            if (p == null || p.domain.equals("appassets.androidplatform.net")) { callback.onSuccess(); return; }
            PendingStore.put(p.domain, p.userText, p.passText);
            if (Build.VERSION.SDK_INT >= 34) {               // Android 14 blocks the window if the browser is the one that opens it; the service may, while Android runs it
                AutofillSupport.openSave(this, p);
                callback.onSuccess();
            } else if (Build.VERSION.SDK_INT >= 28) callback.onSuccess(AutofillSupport.saveIntent(this, p));   // opens NSS right away
            else callback.onSuccess();                                                                   // NSS offers it the next time it is opened
        } catch (Throwable t) {
            callback.onFailure(null);
        }
    }

    private AutofillSupport.Page pageOf(List<FillContext> contexts) {
        if (contexts == null || contexts.isEmpty()) return null;
        AssistStructure s = contexts.get(contexts.size() - 1).getStructure();
        return AutofillSupport.parse(s, getPackageName());
    }
}
