package app.dnmvault;

/**
 * The one login that Android's "Save to NSS?" prompt handed over, kept ONLY in memory, for a few minutes.
 * It is never written to disk: if the process dies or the time runs out it is simply gone.
 */
final class PendingStore {
    private static final long LIFETIME_MS = 3 * 60 * 1000;
    private static String domain, user, pass;
    private static long expires;

    private PendingStore() { }

    static synchronized void put(String d, String u, String p) {
        domain = d; user = u; pass = p;
        expires = System.currentTimeMillis() + LIFETIME_MS;
    }

    /** Returns {domain, user, pass}, or null if there is nothing or it has expired. */
    static synchronized String[] get() {
        if (domain == null) return null;
        if (System.currentTimeMillis() > expires) { clear(); return null; }
        return new String[]{domain, user == null ? "" : user, pass == null ? "" : pass};
    }

    static synchronized void clear() {
        domain = user = pass = null;
        expires = 0;
    }
}
