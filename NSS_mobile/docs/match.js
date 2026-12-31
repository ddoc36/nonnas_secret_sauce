// Website matching for autofill. Pure functions, no page access, so they are easy to test.
//
// The rule is strict on purpose: a saved login is offered for a website only if the saved address
// and the address of the page are the same site (same registrable domain) AND one is the other or
// a subdomain of it. "accounts.example.com" gets the login saved for "example.com", but
// "example.com.evil.net", "evil-example.com" and "mail.example.com" vs "accounts.example.com" do not match.

// Common two-part endings where the "registrable" domain needs three labels (example.co.uk).
const TWO_PART = new Set([
  "co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk", "ltd.uk", "plc.uk", "com.au", "net.au", "org.au", "edu.au", "gov.au",
  "co.nz", "org.nz", "net.nz", "co.jp", "ne.jp", "or.jp", "ac.jp", "com.br", "net.br", "org.br", "com.ar", "com.mx",
  "com.tr", "com.cn", "net.cn", "org.cn", "com.hk", "com.sg", "com.tw", "com.my", "com.ph", "co.kr", "or.kr", "co.in",
  "net.in", "org.in", "co.za", "org.za", "com.ua", "com.pl", "co.il", "com.es", "com.pt", "com.gr", "com.ru", "co.id",
  "co.th", "com.vn", "com.co", "com.pe", "com.ve", "com.eg", "com.sa", "com.ng", "co.ke",
]);

// Shared hosting: every customer gets a subdomain (alice.github.io, bob.github.io), so the "owner" is three labels long.
// Without this, a login saved for the bare suffix would also be offered on any customer's site (found in the security test).
const SHARED = new Set([
  "github.io", "gitlab.io", "netlify.app", "vercel.app", "pages.dev", "workers.dev", "web.app", "firebaseapp.com",
  "herokuapp.com", "appspot.com", "blogspot.com", "azurewebsites.net", "cloudfront.net", "onrender.com", "fly.dev",
  "glitch.me", "wordpress.com", "wixsite.com", "myshopify.com", "s3.amazonaws.com", "ngrok.io", "ngrok-free.app",
  "surge.sh", "translate.goog", "duckdns.org", "no-ip.org", "repl.co", "replit.app", "framer.app", "webflow.io",
]);

const isIp = (h) => /^\d{1,3}(\.\d{1,3}){3}$/.test(h);

/** "https://www.Example.com:8443/login?x=1" -> "example.com". Returns "" if it is not a usable website address. */
export function normHost(input) {
  let s = String(input ?? "").trim().toLowerCase();
  if (!s) return "";
  s = s.replace(/^[a-z][a-z0-9+.-]*:\/\//, "");     // scheme
  s = s.split(/[/?#]/)[0];                           // path, query, fragment
  s = s.replace(/^.*@/, "");                         // user:password@
  s = s.replace(/:\d+$/, "");                        // port
  s = s.replace(/^www\./, "").replace(/\.$/, "");
  return /^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(s) ? s : "";   // letters, digits, dashes (internationalised names arrive as xn--...)
}

/** The "owner" part of a host: example.com for login.example.com, example.co.uk for a.b.example.co.uk. */
export function registrable(host) {
  if (isIp(host)) return host;
  const parts = host.split(".");
  const last2 = parts.slice(-2).join(".");
  if (SHARED.has(host)) return "";                       // the bare shared suffix is nobody's site: it never matches
  const take = TWO_PART.has(last2) || SHARED.has(last2) ? 3 : 2;
  return parts.slice(-take).join(".");
}

/** True if a login saved for `entryUrl` may be offered on a page whose host is `pageHost`. */
export function siteMatches(entryUrl, pageHost) {
  const a = normHost(entryUrl), b = normHost(pageHost);
  if (!a || !b) return false;
  if (!registrable(a) || !registrable(b)) return false;
  if (a === b) return true;
  if (registrable(a) !== registrable(b)) return false;
  return b.endsWith("." + a) || a.endsWith("." + b);
}

/** The name typed on a website, as NSS keeps it: no spaces around it, and an email has no spaces or capitals at all. */
export function cleanUser(user) {
  const s = String(user ?? "").trim(), mail = s.replace(/\s+/g, "").toLowerCase();
  return /^[^@]+@[^@]+$/.test(mail) ? mail : s;
}

/**
 * Is the login typed on a website already in NSS? The same rules as browser_link.py: only the same name or email
 * (after cleanUser) is the same account; the title of the account does not matter.
 * Returns { state: "same" | "changed" | "new", entry }: entry is the one whose password changes, that very website first.
 */
export function findLogin(entries, host, user, pass) {
  const here = entries.filter((e) => siteMatches(e.url, host));
  const mine = here.filter((e) => cleanUser(e.user) === cleanUser(user));
  if ((mine.length || user ? mine : here).some((e) => e.pass === pass)) return { state: "same", entry: null };
  if (!mine.length) return { state: "new", entry: null };
  return { state: "changed", entry: mine.find((e) => normHost(e.url) === normHost(host)) ?? mine[0] };
}

/** A friendly default name for a new account: "github.com" -> "Github". */
export function suggestName(host) {
  const label = registrable(normHost(host) || "").split(".")[0] || "";
  return label ? label[0].toUpperCase() + label.slice(1) : "";
}
