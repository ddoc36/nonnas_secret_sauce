# NSS, Nonna's Secret Sauce: Privacy

Last updated: 30 December 2026. [English](#english) · [Italiano](#italiano)

## English

NSS is a password manager that works on your device. The developer has no server and does not receive, see, sell or share your data. NSS has no ads, analytics or tracking.

**What stays on your device.** Your accounts, passwords and website names are kept in an encrypted file, the vault. Your master password is never saved or sent.

**Google Drive is optional.** NSS contacts Google only if you connect a Google account. In that case:

- NSS asks for one permission, `drive.appdata`. It lets NSS read, write and delete its own files in a hidden folder of your Drive. NSS cannot see your other files.
- NSS stores one file there: a copy of the vault, encrypted on your device before it is sent. Google does not receive your master password or a readable copy of your accounts.
- NSS uses the email address of the Google account to show you which account is connected and, on Android, to connect to it. It is not sent to the developer.
- You sign in on Google's own pages or through Android. NSS does not see your Google password. On the computer, the key that Google gives NSS is kept inside the encrypted vault on that computer and is not copied to Drive. On Android, the system keeps it.

Data from Google is used only to keep your vault the same on your devices. It is not used for advertising, given to others or used to train artificial intelligence. NSS's use of information received from Google APIs adheres to the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including the Limited Use requirements.

**The browser extension.** It is off until you turn it on. It looks for login boxes in the pages you open and exchanges logins only with NSS on your computer. A login you have just typed stays in the browser's memory for up to 3 minutes, so that NSS can ask whether to save it.

**How to delete your data.**

- **Settings > Google Drive > Disconnect and delete the copy** erases the file on Drive and asks Google to withdraw the permission.
- **Disconnect** alone leaves the file on Drive.
- You can also withdraw the permission in your [Google account](https://myaccount.google.com/connections).
- The vault on your device stays until you delete it. On Android, uninstalling NSS deletes it.

Google handles the data on its services under its own [privacy policy](https://policies.google.com/privacy).

**Changes and questions.** Changes to this page will be published here with a new date. For questions, open an [issue](https://github.com/ddoc36/nonnas_secret_sauce/issues). Issues are public: do not write passwords or personal data there.

---

## Italiano

NSS è un password manager che funziona sul tuo dispositivo. Lo sviluppatore non ha server e non riceve, vede, vende o condivide i tuoi dati. NSS non ha pubblicità, statistiche d'uso o tracciamento.

**Cosa resta sul tuo dispositivo.** Account, password e nomi dei siti stanno in un file cifrato, il vault. La master password non viene mai salvata né inviata.

**Google Drive è facoltativo.** NSS contatta Google solo se colleghi un account Google. In quel caso:

- NSS chiede un solo permesso, `drive.appdata`. Gli consente di leggere, scrivere ed eliminare i propri file in una cartella nascosta del tuo Drive. NSS non può vedere gli altri tuoi file.
- NSS ci conserva un solo file: una copia del vault, cifrata sul tuo dispositivo prima dell'invio. Google non riceve la master password né una copia leggibile dei tuoi account.
- NSS usa l'indirizzo email dell'account Google per mostrarti quale account è collegato e, su Android, per collegarsi. Non viene inviato allo sviluppatore.
- L'accesso avviene sulle pagine di Google o tramite Android. NSS non vede la tua password di Google. Sul computer, la chiave che Google dà a NSS sta dentro il vault cifrato di quel computer e non viene copiata su Drive. Su Android la conserva il sistema.

I dati ricevuti da Google servono solo a mantenere uguale il vault sui tuoi dispositivi. Non sono usati per la pubblicità, ceduti ad altri o usati per addestrare intelligenze artificiali. L'uso che NSS fa delle informazioni ricevute dalle API di Google rispetta le [Norme sui dati utente dei servizi API di Google](https://developers.google.com/terms/api-services-user-data-policy), compresi i requisiti di uso limitato (Limited Use).

**L'estensione del browser.** È spenta finché non la attivi. Cerca i campi di accesso nelle pagine che apri e scambia le credenziali solo con NSS sul tuo computer. Le credenziali appena digitate restano nella memoria del browser per 3 minuti al massimo, così NSS può chiederti se salvarle.

**Come eliminare i dati.**

- **Impostazioni > Google Drive**, scollegando ed eliminando la copia: cancella il file su Drive e chiede a Google di revocare il permesso.
- Se scolleghi soltanto, il file resta su Drive.
- Puoi revocare il permesso anche dal tuo [account Google](https://myaccount.google.com/connections).
- Il vault sul dispositivo resta finché non lo elimini. Su Android, disinstallare NSS lo elimina.

Google tratta i dati sui propri servizi secondo le sue [norme sulla privacy](https://policies.google.com/privacy).

**Modifiche e domande.** Le modifiche a questa pagina saranno pubblicate qui con una nuova data. Per domande apri una [segnalazione](https://github.com/ddoc36/nonnas_secret_sauce/issues). Le segnalazioni sono pubbliche: non scriverci password o dati personali.
