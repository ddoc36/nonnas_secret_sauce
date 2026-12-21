"""Language support (English / Italian) for the desktop app.

The language is chosen in this order: the user's saved choice (settings.json, next to
vault.json) > the NSS_LANG environment variable > the system language > English.
"""
import os

import settings

LANGUAGES = {"en": "English", "it": "Italiano"}       # code -> name shown in the menu

STRINGS = {
    "en": {
        "login": "LOG IN", "master_pw": "Master Password", "repeat_pw": "Repeat Master Password",
        "login_hint": "Master Password and Authenticator code", "login_hint_rec": "Master Password and recovery code",
        "recovery_ph": "Recovery code",
        "use_auth": "Use the Authenticator", "lost_auth": "I lost my Authenticator",
        "wait_title": "Please wait", "wait_msg": "Too many attempts. Try again in {s} seconds.",
        "error": "Error", "invalid_creds": "Invalid credentials",
        "recovery_title": "Recovery code",
        "recovery_used": "Logged in. Recovery codes left: {n}.\nSet up a new Authenticator from SECURITY.",
        "setup_intro": "Choose your Master Password (at least {n} characters).\nIt cannot be recovered: don't lose it.",
        "password": "Password", "pw_short": "At least {n} characters are required.", "pw_weak": "This password is too easy to guess: a common word or name with numbers and symbols is the first thing attackers try. Use 4 or more random words (for example: tomato lantern bicycle orbit) or a long random password.",
        "pw_mismatch": "The two passwords don't match.", "continue": "CONTINUE",
        "create_failed": "Could not create the vault:\n{e}",
        "link_title": "LINK YOUR AUTHENTICATOR",
        "link_text": "Open Microsoft Authenticator or Google Authenticator,\nadd an account and scan the QR code.",
        "manual_key": "Or enter this key manually:", "code6_hint": "Then type the 6-digit code shown by the app:",
        "confirm": "CONFIRM", "wrong_code_title": "Wrong code",
        "wrong_code_msg": "The code is incorrect.\nMake sure your phone's date and time are set to automatic.",
        "rc_title": "RECOVERY CODES",
        "rc_text": "If you lose your phone, each code works for a single login.\nSave them now: they won't be shown again.",
        "copy": "COPY", "copied": "COPIED ✅", "saved_check": "I've saved them somewhere safe", "done": "DONE",
        "add_account": "+ ADD ACCOUNT", "security": "🔐 SECURITY",
        "toast_user": "Username copied", "toast_pw": "Password copied", "toast_clip": "Clipboard clears in {s} s",
        "toast_codes": "Recovery codes copied",
        "search_ph": "Search accounts…", "count_1": "1 account", "count_n": "{n} accounts",
        "no_results": "No accounts match your search.",
        "empty_title": "Your vault is empty",
        "empty_text": "Add your first account: site, username and password stay encrypted on this device.",
        "add_first": "+ ADD YOUR FIRST ACCOUNT", "autolock": "Auto-lock", "al_1": "After 1 minute", "al_5": "After 5 minutes", "al_10": "After 10 minutes",
        "al_15": "After 15 minutes", "al_30": "After 30 minutes",
        "delete_title": "Delete", "delete_msg": "Remove this account?",
        "dlg_title": "Account Details", "enter_details": "ENTER DETAILS",
        "site_name": "Site Name", "site_web": "Website (optional), e.g. github.com", "user_email": "Username / Email",
        "no_logo": "No logo loaded", "logo_ok": "Logo loaded ✅", "images": "Images", "bad_image": "Invalid image.",
        "missing_title": "Missing data", "missing_msg": "Enter at least the site name.",
        "load_icon": "LOAD ICON", "generate": "GENERATE", "save": "SAVE", "save_failed": "Could not save:\n{e}",
        "sec_title": "Security",
        "sec_confirm": "Set up a new Authenticator?\nThe current one and your recovery codes will be replaced.",
        "new_auth_title": "New Authenticator", "new_auth_active": "The new Authenticator is active",
        "theme_system": "System", "theme_light": "Light", "theme_dark": "Dark",
        "show_pw": "SHOW",
        "hide_pw": "HIDE",
        "lock_btn": "LOCK",
        "jar_hint": "Tap a jar to copy its password or edit it.",
        "sheet_pw": "COPY PASSWORD",
        "sheet_user": "COPY USERNAME",
        "close_btn": "Close",
        "cook_title": "Stirring the sauce…",
        "tip_label": "Nonna's tip",
        "tip_1": "A long passphrase of four or five random words beats a short, complicated password.",
        "tip_2": "Never reuse a password: one leak should not open every door.",
        "tip_3": "Turn on two-factor authentication everywhere you can, starting with your email.",
        "tip_4": "Got an urgent message asking you to log in? Don't click it: type the website address yourself.",
        "tip_5": "Your master password protects everything. Make it long and never use it anywhere else.",
        "tip_6": "Keep your phone and apps updated: updates fix security holes.",
        "tip_7": "Keep your recovery codes offline, somewhere safe. Each one works only once.",
        "tip_8": "Public Wi-Fi is risky for banking. Use mobile data instead.",
        "tip_9": "Check whether your email appeared in a data breach, and change any password that did.",
        "tip_10": "Never read a one-time code to anyone, not even 'support'. Real support never asks.",
        "tip_11": "Back up your vault: export it now and then and keep the file safe.",
        "tip_12": "Lock your phone with a PIN or biometrics: it is the door to everything inside it.",
        "menu": "⚙",
        "greet_morning": "Good morning", "greet_afternoon": "Good afternoon", "greet_evening": "Good evening", "greet_night": "Late-night cooking?",
        "pantry_1": "1 jar in the pantry", "pantry_n": "{n} jars in the pantry",
        "dish_title": "What's in the jar?", "dish_classic": "Classic", "dish_sugo": "Tomato pasta", "dish_pesto": "Pesto pasta",
        "dish_carbonara": "Carbonara", "dish_amatriciana": "Amatriciana", "dish_gricia": "Gricia", "dish_ragu": "Ragù pasta",
        "dish_lasagne": "Lasagna", "dish_tiramisu": "Tiramisù",
        "settings": "Settings", "sec_security": "Security", "sec_look": "Appearance", "sec_data": "Your data",
        "st_auth": "Authenticator", "st_auth_sub": "Link a new Authenticator app", "st_lang": "Language", "st_theme": "Theme",
        "st_export": "Export vault", "st_export_sub": "Save a backup copy (vault.json)", "st_import": "Import vault",
        "st_import_sub": "Replace this vault with a backup", "toast_saved": "File saved", "cancel": "Cancel",
        "import_title": "Import", "import_confirm": "The current vault will be replaced (a copy is kept as vault.before-import.bak). Continue?",
        "import_ok": "Vault imported. Log in with its Master Password and code.", "done_title": "Done",
        "file_read_err": "Could not read the file.", "err_not_vault": "This is not a vault.json file.",
        "err_corrupted": "The vault.json file is damaged or has unsafe settings.",
        "edit_btn": "EDIT",
        "delete_btn": "DELETE",
        "err_incompatible": "vault.json is from an incompatible version.",
        "err_unreadable": "Could not read vault.json (corrupted file?).",
    },
    "it": {
        "login": "ACCEDI", "master_pw": "Master Password", "repeat_pw": "Ripeti Master Password",
        "login_hint": "Master Password e codice dell'Authenticator", "login_hint_rec": "Master Password e codice di recupero",
        "recovery_ph": "Codice di recupero",
        "use_auth": "Usa l'Authenticator", "lost_auth": "Ho perso l'Authenticator",
        "wait_title": "Attendi", "wait_msg": "Troppi tentativi. Riprova tra {s} secondi.",
        "error": "Errore", "invalid_creds": "Credenziali non valide",
        "recovery_title": "Codice di recupero",
        "recovery_used": "Accesso eseguito. Codici di recupero rimasti: {n}.\nConfigura un nuovo Authenticator da SICUREZZA.",
        "setup_intro": "Scegli la Master Password (almeno {n} caratteri).\nNon si può recuperare: non perderla.",
        "password": "Password", "pw_short": "Servono almeno {n} caratteri.", "pw_weak": "Questa password è troppo facile da indovinare: una parola o un nome comune con numeri e simboli è la prima cosa che un attaccante prova. Usa 4 o più parole a caso (per esempio: pomodoro lanterna bicicletta orbita) o una password lunga e casuale.",
        "pw_mismatch": "Le due password non coincidono.", "continue": "CONTINUA",
        "create_failed": "Impossibile creare il vault:\n{e}",
        "link_title": "COLLEGA L'AUTHENTICATOR",
        "link_text": "Apri Microsoft Authenticator o Google Authenticator,\naggiungi un account e inquadra il QR code.",
        "manual_key": "Oppure inserisci questa chiave a mano:", "code6_hint": "Poi scrivi il codice a 6 cifre mostrato dall'app:",
        "confirm": "CONFERMA", "wrong_code_title": "Codice errato",
        "wrong_code_msg": "Il codice non è corretto.\nControlla che data e ora del telefono siano automatiche.",
        "rc_title": "CODICI DI RECUPERO",
        "rc_text": "Se perdi il telefono, ogni codice vale per un solo accesso.\nSalvali ora: non verranno mostrati di nuovo.",
        "copy": "COPIA", "copied": "COPIATI ✅", "saved_check": "Li ho salvati in un posto sicuro", "done": "FINE",
        "add_account": "+ AGGIUNGI ACCOUNT", "security": "🔐 SICUREZZA",
        "toast_user": "Username copiato", "toast_pw": "Password copiata", "toast_clip": "Gli appunti si svuotano tra {s} s",
        "toast_codes": "Codici di recupero copiati",
        "search_ph": "Cerca account…", "count_1": "1 account", "count_n": "{n} account",
        "no_results": "Nessun account corrisponde alla ricerca.",
        "empty_title": "Il tuo vault è vuoto",
        "empty_text": "Aggiungi il primo account: sito, username e password restano cifrati su questo dispositivo.",
        "add_first": "+ AGGIUNGI IL PRIMO ACCOUNT", "autolock": "Blocco automatico", "al_1": "Dopo 1 minuto", "al_5": "Dopo 5 minuti", "al_10": "Dopo 10 minuti",
        "al_15": "Dopo 15 minuti", "al_30": "Dopo 30 minuti",
        "delete_title": "Elimina", "delete_msg": "Rimuovere questo account?",
        "dlg_title": "Dettagli Account", "enter_details": "INSERISCI DATI",
        "site_name": "Nome Sito", "site_web": "Sito web (facoltativo), es. github.com", "user_email": "Username / Email",
        "no_logo": "Nessun logo caricato", "logo_ok": "Logo caricato ✅", "images": "Immagini", "bad_image": "Immagine non valida.",
        "missing_title": "Dati mancanti", "missing_msg": "Inserisci almeno il nome del sito.",
        "load_icon": "CARICA ICONA", "generate": "GENERA", "save": "SALVA", "save_failed": "Salvataggio non riuscito:\n{e}",
        "sec_title": "Sicurezza",
        "sec_confirm": "Configurare un nuovo Authenticator?\nQuello attuale e i codici di recupero verranno sostituiti.",
        "new_auth_title": "Nuovo Authenticator", "new_auth_active": "Il nuovo Authenticator è attivo",
        "theme_system": "Sistema", "theme_light": "Chiaro", "theme_dark": "Scuro",
        "show_pw": "MOSTRA",
        "hide_pw": "NASCONDI",
        "lock_btn": "BLOCCA",
        "jar_hint": "Tocca un barattolo per copiare la password o modificarlo.",
        "sheet_pw": "COPIA PASSWORD",
        "sheet_user": "COPIA USERNAME",
        "close_btn": "Chiudi",
        "cook_title": "Mescolo il sugo…",
        "tip_label": "Il consiglio della nonna",
        "tip_1": "Una frase lunga di quattro o cinque parole casuali vale più di una password corta e complicata.",
        "tip_2": "Non riutilizzare mai una password: una fuga di dati non deve aprire tutte le porte.",
        "tip_3": "Attiva l'autenticazione a due fattori ovunque puoi, a partire dall'email.",
        "tip_4": "Un messaggio urgente ti chiede di accedere? Non cliccare: scrivi tu l'indirizzo del sito.",
        "tip_5": "La password principale protegge tutto. Falla lunga e non usarla mai altrove.",
        "tip_6": "Tieni aggiornati telefono e app: gli aggiornamenti chiudono falle di sicurezza.",
        "tip_7": "Conserva i codici di recupero offline, in un posto sicuro. Ognuno vale una volta sola.",
        "tip_8": "Il Wi-Fi pubblico è rischioso per la banca. Usa i dati mobili.",
        "tip_9": "Controlla se la tua email è finita in una fuga di dati e cambia le password coinvolte.",
        "tip_10": "Non dettare mai un codice monouso a nessuno, nemmeno al 'supporto'. Il supporto vero non lo chiede.",
        "tip_11": "Fai una copia dell'archivio: ogni tanto esportalo e conserva il file al sicuro.",
        "tip_12": "Blocca il telefono con PIN o biometria: è la porta d'ingresso a tutto ciò che contiene.",
        "menu": "⚙",
        "greet_morning": "Buongiorno", "greet_afternoon": "Buon pomeriggio", "greet_evening": "Buonasera", "greet_night": "Cucina notturna?",
        "pantry_1": "1 barattolo in dispensa", "pantry_n": "{n} barattoli in dispensa",
        "dish_title": "Cosa c'è nel barattolo?", "dish_classic": "Classico", "dish_sugo": "Pasta al sugo", "dish_pesto": "Pasta al pesto",
        "dish_carbonara": "Carbonara", "dish_amatriciana": "Amatriciana", "dish_gricia": "Gricia", "dish_ragu": "Pasta al ragù",
        "dish_lasagne": "Lasagne", "dish_tiramisu": "Tiramisù",
        "settings": "Impostazioni", "sec_security": "Sicurezza", "sec_look": "Aspetto", "sec_data": "I tuoi dati",
        "st_auth": "Authenticator", "st_auth_sub": "Collega una nuova app Authenticator", "st_lang": "Lingua", "st_theme": "Tema",
        "st_export": "Esporta vault", "st_export_sub": "Salva una copia di backup (vault.json)", "st_import": "Importa vault",
        "st_import_sub": "Sostituisci questo vault con un backup", "toast_saved": "File salvato", "cancel": "Annulla",
        "import_title": "Importa", "import_confirm": "Il vault attuale verrà sostituito (ne resta una copia: vault.before-import.bak). Continuare?",
        "import_ok": "Vault importato. Accedi con la sua Master Password e il codice.", "done_title": "Fatto",
        "file_read_err": "Impossibile leggere il file.", "err_not_vault": "Questo non è un file vault.json.",
        "err_corrupted": "Il file vault.json è danneggiato o ha impostazioni non sicure.",
        "edit_btn": "MODIFICA",
        "delete_btn": "ELIMINA",
        "err_incompatible": "Il file vault.json è di una versione non compatibile.",
        "err_unreadable": "Impossibile leggere vault.json (file danneggiato?).",
    },
}

_lang = "en"


def _system_language():
    """'it' if the system language is Italian, otherwise 'en'."""
    try:
        if os.name == "nt":
            import ctypes
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "it" if (lang_id & 0x3FF) == 0x10 else "en"     # 0x10 = LANG_ITALIAN
        for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
            value = os.environ.get(var, "")
            if value:
                return "it" if value.lower().startswith("it") else "en"
    except Exception:
        pass
    return "en"


def init():
    """Picks the language at startup (saved choice > NSS_LANG > system > English)."""
    global _lang
    saved = settings.get("lang")
    default = os.environ.get("NSS_LANG") or os.environ.get("DNM_LANG") or _system_language()
    _lang = next((c for c in (saved, default) if c in LANGUAGES), "en")
    return _lang


def get_lang():
    return _lang


def set_lang(code):
    """Switches language and remembers the choice."""
    global _lang
    if code not in LANGUAGES:
        return
    _lang = code
    settings.save(lang=code)


def t(key, **kw):
    text = STRINGS[_lang].get(key) or STRINGS["en"][key]
    return text.format(**kw) if kw else text
