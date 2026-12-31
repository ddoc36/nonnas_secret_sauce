package app.dnmvault;

import android.app.PendingIntent;
import android.app.slice.Slice;
import android.app.slice.SliceSpec;
import android.content.Context;
import android.content.Intent;
import android.graphics.BlendMode;
import android.graphics.drawable.Icon;
import android.net.Uri;
import android.os.Bundle;
import android.service.autofill.Dataset;
import android.service.autofill.FillRequest;
import android.service.autofill.InlinePresentation;
import android.view.autofill.AutofillId;
import android.view.inputmethod.InlineSuggestionsRequest;
import android.widget.RemoteViews;
import android.widget.inline.InlinePresentationSpec;

import java.util.Collections;
import java.util.List;
import java.util.regex.Pattern;

/**
 * The suggestion above the keyboard (Android 11+, with a keyboard that asks for it). Loaded only there. The keyboard draws it, with its own
 * colors: NSS gives two lines of text and the logo. The format is version 1 of androidx.autofill's InlineSuggestionUi, written by hand to
 * keep NSS without libraries.
 */
final class InlineSupport {
    private static final String V1 = "androidx.autofill.inline.ui.version:v1";
    private static final String VERSIONS = "androidx.autofill.inline.ui.version:key";
    private static final int FLAG_IMMUTABLE = 0x04000000;

    private InlineSupport() { }

    /** null: this keyboard has no place for suggestions, and Android shows the box under the field. */
    static InlinePresentation chip(Context c, FillRequest request, String title, String subtitle) {
        InlineSuggestionsRequest r = request.getInlineSuggestionsRequest();
        if (r == null || r.getMaxSuggestionCount() < 1 || r.getInlinePresentationSpecs().isEmpty()) return null;
        InlinePresentationSpec spec = r.getInlinePresentationSpecs().get(0);
        Bundle style = spec.getStyle();
        List<String> versions = style.getStringArrayList(VERSIONS);
        if (versions == null || !versions.contains(V1)) return null;
        Icon logo = Icon.createWithResource(c, c.getResources().getIdentifier("ic_launcher", "mipmap", c.getPackageName()));
        logo.setTintBlendMode(BlendMode.DST);                 // the logo keeps its colors
        // A long press on the suggestion asks who made it: NSS opens.
        PendingIntent who = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class), FLAG_IMMUTABLE);
        Slice.Builder b = new Slice.Builder(Uri.parse("inline.slice"), new SliceSpec(V1, 1));
        b.addIcon(logo, null, hint("inline_start_icon"));
        b.addText(title, null, hint("inline_title"));
        b.addText(subtitle, null, hint("inline_subtitle"));
        b.addAction(who, new Slice.Builder(b).addHints(hint("inline_attribution")).build(), null);
        b.addText(title + ", " + subtitle, null, hint("inline_content_description"));
        return new InlinePresentation(b.build(), spec, false);
    }

    static void field(Dataset.Builder d, AutofillId id, RemoteViews box, InlinePresentation chip) {
        d.setValue(id, null, (Pattern) null, box, chip);
    }

    private static List<String> hint(String s) { return Collections.singletonList(s); }
}
