package app.dnmvault;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.Charset;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * One file (the encrypted vault) in the hidden folder that Google Drive keeps for NSS: the same calls as gdrive.py of the desktop app.
 * The only place of the app that uses the network, and only with Google's two addresses below. Never called on the screen's thread.
 */
class DriveFile {
    static String API = "https://www.googleapis.com";
    static String REVOKE = "https://oauth2.googleapis.com/revoke";
    private static final String NAME = "nss-vault.json";
    private static final int MAX_FILE = 64 * 1024 * 1024;
    private static final Charset UTF8 = Charset.forName("UTF-8");

    /** kind: offline, auth (sign in again), gone (the file is not there any more), setup, cancelled, server. The same words as drive.js. */
    static class Failed extends Exception {
        final String kind;
        Failed(String kind) { super(kind); this.kind = kind; }
    }

    /** Gives the key of one hour that Google wants with every call; refused: the last one does not work any more. */
    interface Tokens {
        String get(String refused) throws Failed;
    }

    private final Tokens tokens;
    DriveFile(Tokens tokens) { this.tokens = tokens; }

    /** {"id": ...} of the vault on Drive, or null. If two devices created one at the same moment, everyone uses the oldest. */
    Object find() throws Failed {
        String q = "?spaces=appDataFolder&orderBy=createdTime&pageSize=10&q=" + enc("name = '" + NAME + "' and trashed = false") + "&fields=" + enc("files(id,createdTime)");
        JSONArray files = json(call("GET", "/drive/v3/files" + q, null, null)).optJSONArray("files");
        String best = null, when = null;
        for (int i = 0; files != null && i < files.length(); i++) {
            JSONObject f = files.optJSONObject(i);
            if (f == null || f.optString("id").isEmpty()) continue;
            String id = f.optString("id"), at = f.optString("createdTime");
            int c = when == null ? -1 : at.compareTo(when);
            if (c < 0 || (c == 0 && id.compareTo(best) < 0)) { best = id; when = at; }
        }
        return best == null ? JSONObject.NULL : pair(best, null);
    }

    /** The md5 of the content: it changes when another device has written. */
    String stamp(String id) throws Failed {
        JSONObject f = json(call("GET", file(id) + "?fields=" + enc("md5Checksum,trashed"), null, null));
        if (f.optBoolean("trashed")) throw new Failed("gone");
        return f.optString("md5Checksum");
    }

    String read(String id) throws Failed {
        return new String(call("GET", file(id) + "?alt=media", null, null), UTF8);
    }

    String write(String id, String text) throws Failed {
        return json(call("PATCH", "/upload" + file(id) + "?uploadType=media&fields=md5Checksum", text.getBytes(UTF8), "application/json")).optString("md5Checksum");
    }

    Object create(String text) throws Failed {
        String edge = java.util.UUID.randomUUID().toString().replace("-", "");
        String body = "--" + edge + "\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{\"name\":\"" + NAME + "\",\"parents\":[\"appDataFolder\"],\"mimeType\":\"application/json\"}\r\n--"
                + edge + "\r\nContent-Type: application/json\r\n\r\n" + text + "\r\n--" + edge + "--";
        JSONObject f = json(call("POST", "/upload/drive/v3/files?uploadType=multipart&fields=" + enc("id,md5Checksum"), body.getBytes(UTF8), "multipart/related; boundary=" + edge));
        if (f.optString("id").isEmpty()) throw new Failed("server");
        return pair(f.optString("id"), f.optString("md5Checksum"));
    }

    void delete(String id) throws Failed { call("DELETE", file(id), null, null); }

    /** Tells Google to forget the permission given to NSS, on every device. */
    void revoke() throws Failed {
        http("POST", REVOKE, null, ("token=" + enc(tokens.get(null))).getBytes(UTF8), "application/x-www-form-urlencoded");
    }

    // ----------------------------------------------------------------
    private static String file(String id) throws Failed {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,200}")) throw new Failed("server");      // it becomes part of the address
        return "/drive/v3/files/" + id;
    }

    private static Object pair(String id, String md5) throws Failed {
        try { return new JSONObject().put("id", id).put("md5", md5); } catch (JSONException e) { throw new Failed("server"); }
    }

    private static String enc(String s) {
        try { return URLEncoder.encode(s, "UTF-8"); } catch (IOException e) { throw new IllegalStateException(e); }
    }

    private static JSONObject json(byte[] b) throws Failed {
        try { return new JSONObject(new String(b, UTF8)); } catch (JSONException e) { throw new Failed("server"); }
    }

    private byte[] call(String method, String path, byte[] body, String type) throws Failed {
        String key = tokens.get(null);
        try {
            return http(method, API + path, key, body, type);
        } catch (Failed e) {
            if (!"auth".equals(e.kind)) throw e;
            return http(method, API + path, tokens.get(key), body, type);                        // it had expired: once more with a new one
        }
    }

    private static byte[] http(String method, String url, String key, byte[] body, String type) throws Failed {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setRequestMethod(method);
            c.setInstanceFollowRedirects(false);                                                  // the key goes to Google only
            c.setConnectTimeout(15000);
            c.setReadTimeout(30000);
            c.setUseCaches(false);
            if (key != null) c.setRequestProperty("Authorization", "Bearer " + key);
            if (body != null) {
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", type);
                c.setFixedLengthStreamingMode(body.length);
                try (OutputStream out = c.getOutputStream()) { out.write(body); }
            }
            int code = c.getResponseCode();
            if (code >= 200 && code < 300) return all(c.getInputStream(), MAX_FILE);
            String why = new String(all(c.getErrorStream(), 1 << 20), UTF8);
            if (code == 401 || why.contains("insufficientPermissions") || why.contains("ACCESS_TOKEN_SCOPE_INSUFFICIENT")) throw new Failed("auth");
            throw new Failed(code == 404 ? "gone" : "server");
        } catch (IOException e) {
            throw new Failed("offline");
        } finally {
            if (c != null) c.disconnect();
        }
    }

    private static byte[] all(InputStream in, int max) throws IOException, Failed {
        if (in == null) return new byte[0];
        try (InputStream i = in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            for (int n; (n = i.read(buf)) > 0; ) {
                if (out.size() + n > max) throw new Failed("server");
                out.write(buf, 0, n);
            }
            return out.toByteArray();
        }
    }
}
