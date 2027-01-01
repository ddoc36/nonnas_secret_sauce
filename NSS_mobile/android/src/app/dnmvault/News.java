package app.dnmvault;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

import org.json.JSONException;
import org.json.JSONObject;

/**
 * Is there a newer NSS? Only for whoever said yes, or presses "Check now". GitHub is asked for the number of the last release: it sees
 * the internet address of the phone, like every website, and nothing about the vault. Nothing is downloaded or installed.
 */
final class News {
    static final String PAGE = "https://github.com/ddoc36/nonnas_secret_sauce/releases/latest";
    private static final String API = "https://api.github.com/repos/ddoc36/nonnas_secret_sauce/releases/latest";

    private News() { }

    /** The answer goes to page.tell({id: key, ok, value: "v2.2.0" | error}). */
    static void latest(final int key, final Drive.Page page) {
        new Thread(new Runnable() {
            public void run() {
                JSONObject out = new JSONObject();
                try {
                    out.put("id", key);
                    try {
                        out.put("value", new JSONObject(read()).getString("tag_name")).put("ok", true);
                    } catch (Exception e) {
                        out.put("ok", false).put("error", "offline");
                    }
                } catch (JSONException impossible) {
                    return;
                }
                page.tell(out.toString());
            }
        }).start();
    }

    /** Looks for the project among the ones the user has starred (a public list): page.tell({id, ok, value: "yes" | "no"}). */
    static void starred(final int key, final String user, final Drive.Page page) {
        new Thread(new Runnable() {
            public void run() {
                JSONObject out = new JSONObject();
                try {
                    out.put("id", key);
                    try {
                        String found = "no";
                        if (user != null && user.matches("[A-Za-z0-9-]{1,39}")) {
                            for (int n = 1; n <= 10 && found.equals("no"); n++) {
                                String list = read("https://api.github.com/users/" + user + "/starred?per_page=100&page=" + n);
                                org.json.JSONArray repos = new org.json.JSONArray(list);
                                for (int i = 0; i < repos.length(); i++)
                                    if ("ddoc36/nonnas_secret_sauce".equalsIgnoreCase(repos.getJSONObject(i).optString("full_name"))) found = "yes";
                                if (repos.length() < 100) break;
                            }
                        }
                        out.put("value", found).put("ok", true);
                    } catch (java.io.FileNotFoundException noSuchUser) {
                        out.put("value", "no").put("ok", true);
                    } catch (Exception e) {
                        out.put("ok", false).put("error", "offline");
                    }
                } catch (JSONException impossible) {
                    return;
                }
                page.tell(out.toString());
            }
        }).start();
    }

    private static String read() throws java.io.IOException { return read(API); }

    private static String read(String address) throws java.io.IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(address).openConnection();
        try {
            c.setConnectTimeout(15000);
            c.setReadTimeout(15000);
            c.setInstanceFollowRedirects(false);
            c.setRequestProperty("Accept", "application/vnd.github+json");
            c.setRequestProperty("User-Agent", "NSS");
            if (c.getResponseCode() == 404) throw new java.io.FileNotFoundException();
            if (c.getResponseCode() != 200) throw new java.io.IOException("HTTP " + c.getResponseCode());
            InputStream in = c.getInputStream();
            ByteArrayOutputStream all = new ByteArrayOutputStream();
            byte[] part = new byte[8192];
            for (int n; (n = in.read(part)) > 0; ) {
                all.write(part, 0, n);
                if (all.size() > 1 << 22) throw new java.io.IOException("too large");
            }
            return all.toString("UTF-8");
        } finally {
            c.disconnect();
        }
    }
}
