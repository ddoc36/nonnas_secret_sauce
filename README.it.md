<p align="center">
  <img src="NSS_mobile/docs/icons/icon-512.png" alt="Logo di NSS: un pomodoro a forma di scudo, con una serratura verde" width="140">
</p>
<h1 align="center">NSS, Nonna's Secret Sauce</h1>
<p align="center"><a href="README.md">English</a> &middot; <b>Italiano</b></p>
<p align="center">
  <b>Il gestore di password che ricorda al posto tuo.</b><br>
  Gratuito, cifrato, per Android, Windows e Linux. In inglese e in italiano.
</p>
<p align="center">
  <a href="../../releases/latest/download/NSS.apk"><img src="media/button_android.svg" alt="Scarica NSS per Android" height="56"></a>&nbsp;
  <a href="#windows"><img src="media/button_windows.svg" alt="Windows" height="56"></a>&nbsp;
  <a href="#linux"><img src="media/button_linux.svg" alt="Linux" height="56"></a>
</p>
<p align="center">
  <a href="#installazione">Installazione</a> &middot; <a href="#primo-avvio">Primo avvio</a> &middot; <a href="#ogni-giorno">Ogni giorno</a> &middot; <a href="#come-ti-protegge">Sicurezza</a>
</p>

https://github.com/user-attachments/assets/8430d6cd-8997-4234-8240-b105865124c6

<p align="center"><sub>NSS in 44 secondi. Se il video non parte qui, <a href="../../raw/main/media/NSS_spot_it.mp4">scaricalo</a>.</sub></p>

In NSS ogni account ha il suo formato di pasta: lo tocchi e sei dentro. Quelli che usi di più hanno un posto più grande.

- **Compila i tuoi accessi** nel browser del telefono e del computer.
- **Salva quelli nuovi.** Quando sei entrato in un sito che NSS non conosce, una scheda mostra sito, nome utente e password: **Salva** o **Non salvare**.
- **Crea password forti**, venti caratteri a caso con un tocco.
- **Resta con te.** Niente abbonamenti, niente tracciamento, nessun nostro server. Funziona anche senza internet.
- **Può tenere uguali telefono e computer**, con il tuo Google Drive, se vuoi. Google riceve solo il vault cifrato.
- **Ha una via di rientro.** Con i codici di recupero scegli una nuova master password.

<p align="center">
  <img src="NSS_mobile/screenshots/unlock.png" alt="Android: la schermata di sblocco" width="19%">
  <img src="NSS_mobile/screenshots/home.png" alt="Android: gli account come riquadri colorati, ognuno con un formato di pasta" width="19%">
  <img src="NSS_desktop/screenshots/vault.png" alt="Computer: l'account più usato ha il riquadro più grande" width="58%">
</p>

## Installazione

### Android

Android 7 o più recente. Per compilare gli accessi serve Android 9.

1. Sul telefono **[scarica NSS.apk](../../releases/latest/download/NSS.apk)**.
2. Apri il file e consenti l'installazione quando Android lo chiede.
3. Apri **NSS** e segui il [primo avvio](#primo-avvio).

**Per far compilare e salvare gli accessi a NSS:**

1. In NSS apri **Impostazioni** e attiva **Servizio di compilazione**. Si apre Android: scegli **NSS**.
2. Torna in NSS. Poi premi **Browser**, scegli il tuo e apri le sue impostazioni. In Chrome scegli **Usa un altro servizio di compilazione automatica** e riavvialo.

È tutto: tocca una casella di accesso e NSS ti suggerisce l'account, senza uscire dal browser. Dopo un accesso con una password nuova, Android chiede se salvarla; premi **Salva** e NSS mostra la sua scheda, dove controlli la password e correggi il nome utente. Per non avere due app che ti chiedono di salvare lo stesso accesso, [spegni il salva password del browser](#browser-telefono).

### Windows

1. Installa **[Python](https://www.python.org/downloads/)**. Nella sua prima finestra spunta **Add python.exe to PATH**.
2. **[Scarica NSS](../../archive/refs/heads/main.zip)** ed estrai il file.
3. Apri la cartella `NSS_desktop` e fai doppio clic su **`build.bat`**. Quando chiede dove salvare il programma, premi **Invio**. Ci vuole qualche minuto e serve internet.
4. Apri `dist`, poi `NSS`, e fai doppio clic su **`NSS.exe`**.

### Linux

1. Su Ubuntu e Debian apri un terminale e avvia:

```bash
sudo apt install python3-tk python3-venv python3-dev binutils
```

2. **[Scarica NSS](../../archive/refs/heads/main.zip)** ed estrai il file.
3. Apri un terminale nella cartella `NSS_desktop` e avvia la riga qui sotto. Quando chiede dove salvare il programma, premi **Invio**.

```bash
bash build.sh
```

4. Apri `dist`, poi `NSS`, e avvia **`NSS`**.

Vuoi il programma in un'altra cartella, o una versione più vecchia? Vedi [Altro sull'installazione](#altro-installazione).

### Chrome, Edge e Brave sul computer

In NSS apri **Impostazioni > Estensione del browser** e attivala. Una guida resta sullo schermo mentre lavori:

1. **Scegli il browser.** NSS lo apre e copia l'indirizzo che serve.
2. **Incolla l'indirizzo** nella barra in alto, premi Invio e attiva la **Modalità sviluppatore**.
3. Premi **Carica estensione non pacchettizzata** e scegli la cartella: **Copia**, in NSS, ti dà il percorso.
4. Premi il pulsante di NSS nel browser e **scrivi il codice di 6 cifre** che NSS mostra. Si fa una volta sola.

<p align="center"><img src="NSS_desktop/screenshots/browser.png" alt="NSS suggerisce due account sotto la casella di accesso di un sito" width="56%"></p>

Il browser avvisa che l'estensione può leggere e modificare i dati sui siti. Le serve per trovare le caselle di accesso: [ecco cosa ne fa](#lestensione-del-browser).

## Primo avvio

NSS chiede una cosa alla volta. **È il mio primo dispositivo** crea un vault nuovo:

1. **Scegli una master password**, l'unica che dovrai ricordare. Quattro parole a caso vanno bene, per esempio `pomodoro lanterna bicicletta orbita`.
2. **Collega il tuo Authenticator** (Google Authenticator, Microsoft Authenticator o un'app simile) e scrivi il codice di 6 cifre. Sul computer inquadri un QR; sul telefono NSS apre l'app per te.
3. **Salva gli 8 codici di recupero**: copiali o stampali. Si vedono una volta sola.
4. **Collega Google Drive** se vuoi gli stessi account sugli altri dispositivi, oppure fallo [più tardi](#google-drive).

**Uso già NSS altrove** porta qui i tuoi account, da Google Drive o da un file di backup. Usa la master password e il codice dell'Authenticator che hai già: nell'Authenticator non c'è niente da aggiungere.

Alla fine il telefono ti chiede se vuoi entrare con l'impronta o con il viso, e NSS ti chiede se deve [avvisarti delle nuove versioni](#nuove-versioni).

## Ogni giorno

| Vuoi | Fai così |
| --- | --- |
| Accedere a un sito dal computer | Fai clic sulla pagina. Se per quel sito hai un solo account, NSS lo compila. Se ne hai di più, scegli dall'elenco sotto la casella |
| Accedere a un sito dal telefono | Tocca la casella di accesso, poi NSS |
| Copiare una password | Tocca l'account, poi l'icona di copia accanto alla password. Gli appunti si svuotano dopo 30 secondi |
| Controllare quello che hai scritto | Premi l'occhio in qualsiasi casella della password |
| Salvare un accesso nuovo | Accedi come sempre. Quando sei dentro, premi **Salva** sulla scheda di NSS; la matita corregge il nome utente |
| Entrare con il dito o con il viso | Sul telefono, **Impostazioni > Impronta digitale** o **Riconoscimento del viso** |
| Avere gli stessi account ovunque | **Impostazioni > Google Drive** su ogni dispositivo |
| Tenere una copia in un file | **Impostazioni > Esporta vault** |
| Cambiare il disegno di un account | Toccalo, poi **Modifica**: quattordici formati di pasta, sedici colori, o la tua icona. Qualche altro formato è nascosto: lo devi trovare |
| Trovare un account | Tocca la lente e scrivi una parte del nome |
| Passare da chiaro a scuro | Il tasto con il sole e la luna |
| Cambiare lingua | Il tasto tondo con **EN** o **IT** |
| Scegliere quali formati e colori vengono proposti | **Impostazioni > Personalizzazione** |
| Avere aiuto | **Aiuto** nella schermata di accesso |
| Cambiare quando NSS si blocca da solo | **Impostazioni > Blocco automatico** |
| Avere tutti i riquadri uguali | **Impostazioni > Più grandi se usati di più** |

I riquadri crescono con l'uso: contano sia le password che copi sia gli accessi che NSS compila. L'account più usato ha il riquadro grande, i due successivi uno medio, e niente diventa più grande di così. I posti si decidono quando sblocchi, quindi niente si sposta sotto il dito.

### Google Drive

In **Impostazioni > Google Drive** premi **Collega account Google**, su ogni dispositivo, con lo stesso account.

- **Quanto è veloce:** con NSS aperto e sbloccato, una modifica arriva agli altri dispositivi in pochi secondi. Un dispositivo bloccato o chiuso la riceve appena lo sblocchi.
- **Cosa riceve Google:** il vault cifrato, in una cartella nascosta che solo NSS può aprire. Non la tua master password, non i nomi dei siti. NSS non può vedere il resto del tuo Drive.
- **Le modifiche fatte insieme su due dispositivi** vengono unite account per account; se entrambi hanno cambiato lo stesso account, resta l'ultima modifica.
- **Se ogni dispositivo ha già il suo vault**, il secondo chiede la password e il codice dell'Authenticator del primo, poi unisce gli account. Da quel momento entrambi usano quella password e quell'Authenticator.
- **Per smettere:** **Scollega** lascia tutto dov'è. **Scollega ed elimina la copia** cancella anche il file su Drive e ferma gli altri dispositivi.

Dice che Google Drive non è configurato? Chi crea NSS deve prima [registrarlo su Google](#configurare-google-drive).

### Nuove versioni

Se dici di sì, NSS chiede a GitHub una volta al giorno il numero dell'ultima versione. Quando ce n'è una più nuova, un avviso resta sopra i tuoi account ogni volta che apri NSS, finché non la installi. GitHub vede il tuo indirizzo internet, come ogni sito che apri, e niente del tuo vault. NSS non scarica e non installa mai nulla da solo. Puoi cambiare idea, o controllare a mano, in **Impostazioni > Aggiornamenti**.

### Se perdi qualcosa

Premi **Aiuto**, in alto a sinistra nella schermata di accesso, sul telefono e sul computer.

| Hai perso | Fai così |
| --- | --- |
| La master password | **Aiuto > Ho dimenticato la password**, poi un codice di recupero e il codice dell'Authenticator |
| L'Authenticator | **Aiuto > Ho perso l'Authenticator**, poi la password e un codice di recupero |
| Entrambi | **Aiuto > Ho dimenticato la password > Ho perso anche l'Authenticator**, poi due codici di recupero diversi |
| Il dispositivo | Installa NSS su quello nuovo e scegli **Uso già NSS altrove**: da Google Drive o dal tuo file |
| L'accesso a questo vault, ma hai un backup che sai aprire | **Aiuto > Reinstalla NSS da un backup** |

**Reinstalla NSS da un backup** è come una nuova installazione che parte dal tuo file `.json`, o dalla copia su Google Drive:

- Tornano tutte le password che sono nel file. Gli account aggiunti dopo quel backup non ci sono.
- Servono la Master Password **di quel backup** e un codice del suo Authenticator. Vanno bene anche i suoi codici di recupero. Il file da solo, o il file con la sola password, non bastano.
- Il vault attuale viene sostituito solo dopo che il backup si è davvero aperto, e ne resta una copia. Sul computer è accanto al vault, con la data nel nome (`vault.before-restore-….bak`); sul telefono resta dentro l'app.

Senza la master password **e** senza i codici di recupero nessuno può aprire il vault, nemmeno noi.

> **Prima di disinstallare l'app Android, esporta il vault.** Android lo cancella insieme all'app.

### Se vieni dalla 2.0

Installa la 2.1 sopra la 2.0: il vault resta dov'è. Sono cambiate tre cose:

- Ogni account ha un formato di pasta e un colore; puoi cambiarli con **Modifica**. I temi di colore non ci sono più.
- Il file di backup automatico non c'è più: al suo posto c'è Google Drive, e **Esporta vault** crea ancora un file quando ne vuoi uno. NSS non tocca il file di backup che hai già. Eliminalo quando non ti serve più.
- L'app Android ora chiede il permesso di usare internet. Lo usa solo per Google Drive e, se dici di sì, per cercare nuove versioni.

### Se vieni dalla 1.0 o dalla 1.1

1. **Prima esporta il vault**, e tieni la copia finché non hai controllato che ci sia tutto.
2. Aggiorna NSS su **tutti** i tuoi dispositivi. Le versioni vecchie non aprono un vault convertito dalla 2.0.
   **Su Android** la 2.0 è firmata con una chiave nuova, quindi non si installa sopra la 1.x: controlla di avere il file esportato **fuori dall'app**, disinstalla il vecchio NSS, installa quello nuovo e scegli **Ho un file di backup**.
3. Entra con la tua password. NSS converte il vault e mostra **8 nuovi codici di recupero**: salvali, quelli vecchi smettono di funzionare.
4. Riattiva lo sblocco con impronta o viso e la compilazione automatica.
5. Quando tutto funziona, elimina i vecchi backup e le vecchie esportazioni: i codici vecchi li aprono ancora.

---

## Come ti protegge

| Parte | Cosa usa NSS |
| --- | --- |
| Vault | AES-256-GCM con una chiave casuale di 256 bit. È tutto cifrato, anche i nomi dei siti |
| Master password | Argon2id con 64 MiB di memoria per ogni tentativo. Almeno 10 caratteri; parole comuni, nomi e sequenze vengono rifiutati |
| Secondo passaggio | Codice di 6 cifre da un'app Authenticator (TOTP); un codice non si può usare due volte |
| Codici di recupero | 8 codici di 28 caratteri casuali (circa 138 bit), ognuno con Argon2id. Un codice usato smette di funzionare |
| Accessi sbagliati | Un'attesa di 2, 4, 8, fino a 60 secondi |
| Impronta e viso | La chiave del vault è custodita dal chip sicuro del telefono (Android Keystore) |
| Appunti | Svuotati dopo 30 secondi e quando NSS si blocca; su Windows restano fuori dalla cronologia degli appunti |
| Rete | Usata per Google Drive, solo se colleghi un account, e per chiedere a GitHub il numero dell'ultima versione, solo se dici di sì o premi **Controlla adesso**. Nient'altro. Sul telefono la pagina che contiene le tue password non ha accesso alla rete |
| Google Drive | Il file è lo stesso vault cifrato. NSS chiede solo la sua cartella nascosta (`drive.appdata`). Sul computer la chiave di Google sta dentro il vault cifrato; sul telefono la conserva Android |

**I computer quantistici** minacciano la crittografia a chiave pubblica. NSS non si basa su quella per proteggere il vault: nessun attacco quantistico conosciuto rompe AES-256 e Argon2id.

**L'intelligenza artificiale** non può rompere questa cifratura, ma può indovinare le password che le persone inventano. Usa parole a caso, senza niente che parli di te.

### L'estensione del browser

- **È spenta** finché non la attivi. Ogni browser si collega con un codice che vale una volta sola e si può scollegare quando vuoi.
- **Non conserva password.** Chiede a NSS un solo accesso, per il sito in cui ti trovi, solo su https. NSS ricontrolla il sito prima di rispondere.
- **Niente viene compilato prima che tu tocchi la pagina**, quindi una pagina non può raccogliere accessi solo perché l'hai aperta. Un accesso si compila da solo unicamente sul sito esatto salvato con lui. Gli indirizzi simili e i riquadri di altri siti non ricevono nulla.
- **L'elenco e la domanda Salva sono di NSS, non della pagina.** Un clic conta solo se il browser conferma che la finestra era tutta visibile, quindi una pagina non può ingannarti nascondendola.
- **Chiede di salvare solo quando sei entrato**: mai dopo la sola mail, e non mentre la casella della password è ancora sulla pagina.
- **Dopo l'accesso**, quello che hai scritto resta nella memoria del browser finché premi **Salva** o **Non salvare**, per 3 minuti al massimo. L'estensione non lo scrive mai su disco.
- **Non preme mai il tasto di accesso** e non compila mai le caselle "nuova password".
- Parla con NSS attraverso un canale privato sul tuo computer, protetto da una chiave che cambia a ogni avvio.

### Limiti, detti chiaramente

- NSS **non** ha avuto una verifica professionale indipendente. È stato attaccato con i nostri test di intrusione prima della 1.0, e ogni versione ha test di sicurezza automatici.
- L'estensione è stata provata in Chrome su Linux. Edge e Brave usano lo stesso motore.
- Un file del vault rubato è sicuro solo quanto la tua master password. L'Authenticator protegge la schermata di accesso, non il file. La copia su Google Drive è un file di questo tipo: chi entra nel tuo account Google potrebbe prenderla e provare delle password. Se colleghi Drive, usa una master password lunga e proteggi l'account Google con la verifica in due passaggi.
- Dopo che cambi la master password, una vecchia copia che qualcuno ha già preso si apre ancora con quella vecchia.
- Un codice di recupero apre il file del vault, come la password. Tieni i codici offline.
- Il riconoscimento del viso è più debole dell'impronta: alcuni telefoni accettano una foto.
- Chi controlla il tuo dispositivo, per esempio con un malware, vede quello che vedi tu. Con l'estensione collegata e NSS sbloccato, un programma del genere potrebbe anche chiedere gli accessi.

## Dettagli tecnici

<details>
<summary><b id="altro-installazione">Altro sull'installazione su Windows e Linux</b></summary>

**Un'altra cartella.** Quando `build.bat` o `build.sh` chiede dove salvare il programma, scrivi il percorso intero, per esempio `C:\Programmi NSS` oppure `~/app`. Se premi Invio usa `NSS_desktop/dist`.

**Su Windows e Linux** tieni insieme tutta la cartella `NSS`: il programma da solo non funziona. Puoi spostarla quando vuoi, e quando il programma funziona puoi eliminare il codice. Il tuo vault è [da un'altra parte](#dettagli-tecnici), quindi non viene toccato. Se usi l'estensione del browser, caricala di nuovo dal posto nuovo.

**Python** deve essere 3.10 o più recente.

**Un'altra versione.** Nelle [Release](../../releases) apri quella che vuoi: `NSS.apk` è per Android, **Source code (zip)** è per Windows e Linux.

**Avviarlo con Python.** Senza creare il programma, da un terminale nella cartella `NSS_desktop`. Su Linux:

```bash
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
python main.py
```

Le volte successive bastano `. venv/bin/activate` e `python main.py`.

</details>

<details>
<summary><b id="browser-telefono">Preparare il browser del telefono</b></summary>

**Se usi la compilazione automatica, spegni anche il salva password del browser.** Altrimenti il browser e NSS propongono tutti e due di compilare e di salvare, uno sopra l'altro. Quello che hai già salvato nel browser non viene cancellato: aggiungilo a NSS prima di farne a meno.

**Chrome** (135 o più recente), dopo aver scelto NSS come spiegato sopra:

1. In Chrome tocca **⋮ > Impostazioni > Compilazione automatica e password > Gestore delle password di Google**, poi l'ingranaggio in basso a destra, e disattiva **Chiedi di salvare le password**.
2. Torna in **Impostazioni > Compilazione automatica e password > Impostazioni di compilazione automatica** e scegli **Usa un altro servizio di compilazione automatica**. NSS può portarti a questa impostazione.
3. Tocca **Riavvia Chrome**.

Da quel momento Chrome non compila più nemmeno indirizzi e carte di Google. Per tornare indietro scegli **Usa Compilazione automatica Google**.

**Altri browser** (i nomi possono cambiare con la versione e con la lingua):

| Browser | Cosa fare |
|---|---|
| Firefox | Nelle impostazioni delle password scegli di non salvarle mai, poi spegni la compilazione automatica in Firefox |
| Samsung Internet | Nelle impostazioni di nomi utente e password spegni il salvataggio dei dati di accesso e l'accesso automatico |
| Brave | Nei servizi di compilazione automatica scegli di usare un altro servizio e riavvia Brave, poi spegni il salvataggio nelle impostazioni delle password |
| Edge e altri | Nelle impostazioni delle password spegni la richiesta di salvarle. Se c'è l'opzione per usare un altro servizio di compilazione automatica, sceglila |

</details>

<details>
<summary><b>Dove sono i dati</b></summary>

| | |
| --- | --- |
| Android | nello spazio privato dell'app |
| Windows | `%APPDATA%\NSS\vault.json` |
| Linux | `~/.nss/vault.json` |

Telefono e computer usano lo stesso file. Sul computer, `settings.json` accanto al vault contiene la lingua e scelte simili, mai password. La variabile d'ambiente `NSS_VAULT_FILE` sposta il vault altrove.

**Formato del vault, versione 4:** `{"v", "kdf", "salt", "wrap", "rkdf", "rsalt", "rec", "nonce", "data"}`. `data` contiene gli account, cifrati con una chiave casuale. `wrap` è quella chiave, cifrata con una derivata dalla master password; `rec` è la stessa chiave, una volta per ogni codice di recupero. I dettagli sono all'inizio di `vault.py` e `vault.js`. I vault di NSS 1.0 e 1.1 si aprono ancora e vengono convertiti al primo accesso.

</details>

<details>
<summary><b>Com'è fatto il progetto</b></summary>

| Percorso | Cos'è |
| --- | --- |
| `NSS_mobile/docs/` | Schermate e cifratura dell'app (JavaScript): `app.js`, `vault.js`, `sync.js`, `drive.js`, `match.js`, `i18n.js`, `style.css` |
| `NSS_mobile/android/` | La parte Android (Java): impronta, compilazione, Google Drive, stampa, nuove versioni |
| `NSS_desktop/main.py` | La finestra per il computer |
| `NSS_desktop/vault.py` | Cifratura, codici di accesso, recupero. Niente interfaccia |
| `NSS_desktop/build.bat`, `build.sh`, `build_app.py` | Creano il programma per Windows e Linux |
| `NSS_desktop/look.py`, `tiles_tk.py`, `motion.py` | Colori, formati di pasta, riquadri e movimenti |
| `NSS_desktop/gdrive.py`, `drive_sync.py`, `sync.py` | Google Drive: la rete, quando sincronizzare, come si uniscono due copie |
| `NSS_desktop/printer.py`, `news.py`, `support.py` | Stampa dei codici di recupero, ricerca di nuove versioni, tasto per le donazioni |
| `NSS_desktop/browser_extension/` | L'estensione per Chrome, Edge e Brave |
| `NSS_desktop/browser_link.py`, `nss_host.py`, `sitematch.py` | Il lato computer dell'estensione |
| `media/` | I video, in inglese e in italiano, e i pulsanti di questa pagina |

</details>

<details>
<summary><b id="configurare-google-drive">Configurare Google Drive (per chi crea NSS)</b></summary>

Google vuole che ogni programma che usa Drive sia registrato. È gratis e si fa una volta sola, su [console.cloud.google.com](https://console.cloud.google.com):

1. Crea un progetto, poi in **API e servizi > Libreria** attiva la **Google Drive API**.
2. In **Google Auth Platform** scrivi il nome dell'app e il tuo indirizzo, e scegli **Esterno**. In **Accesso ai dati** aggiungi l'ambito `https://www.googleapis.com/auth/drive.appdata`.
3. In **Pubblico** premi **Pubblica app**, così che risulti **In produzione**. Finché è in "Test", Google scollega ogni dispositivo dopo 7 giorni.
4. **Computer:** in **Client** creane uno di tipo **App desktop** e scarica il suo JSON. Rinominalo `google_client.json` e mettilo in `NSS_desktop`, accanto a `main.py`, prima di avviare o creare NSS.
5. **Android:** crea un altro client di tipo **Android**, nello stesso progetto, con nome del pacchetto `app.dnmvault` e lo SHA-1 della chiave che firma il tuo APK:

```bash
keytool -list -v -keystore /percorso/della/tua.jks
```

Nell'app non va messo niente: Google la riconosce da quella firma. Un APK firmato con un'altra chiave non può collegarsi.

`google_client.json` non contiene la password di nessuno, ma non pubblicarlo: altri potrebbero spacciare il loro programma per il tuo.

</details>

<details>
<summary><b>Creare l'APK da soli</b></summary>

```bash
sudo apt-get install -y openjdk-17-jdk-headless aapt apksigner zipalign dalvik-exchange libandroid-23-java
cd NSS_mobile/android
COMPILE_JAR=$ANDROID_HOME/platforms/android-34/android.jar \
KEYSTORE=/percorso/della/tua.jks KEYSTORE_PASS=... VERSION_NAME=2.1.1 VERSION_CODE=21 ./build-apk.sh
```

Il risultato è `build/NSS.apk`. Firma sempre con la stessa chiave, altrimenti Android rifiuta l'aggiornamento, e aumenta `VERSION_CODE` ogni volta. Non pubblicare mai la chiave.

Se hai solo un APK non firmato, `python NSS_mobile/android/sign_apk.py` lo firma con la tua chiave senza gli strumenti Android.

</details>

<details>
<summary><b>Avviare i test</b></summary>

```bash
cd NSS_mobile                                # Node 20 o più recente
node tests/security.mjs
node tests/sync.mjs                          # unione di due copie

cd ../NSS_desktop                            # su Linux senza schermo, metti prima "xvfb-run -a"
python tests/test_vault.py                   # cifratura, codici, file
python tests/test_security.py                # vault manomessi, password deboli
python tests/test_browser.py                 # il lato NSS dell'estensione
python tests/test_browser_setup.py           # la guida che aggiunge l'estensione
python tests/test_first_run.py               # primo avvio, sul primo dispositivo e sugli altri
python tests/test_v11.py                     # recupero, ripristino
python tests/test_v12.py                     # formato 4 del vault, conversione dei vault vecchi
python tests/test_help.py                    # Aiuto: password o Authenticator persi, ripristino da un backup
python tests/test_leave.py                   # blocco quando riduci a icona
python tests/test_sync.py                    # Google Drive, con un Google finto
python tests/test_drive_gui.py               # Google Drive nella finestra
python tests/test_gui.py                     # tutta la finestra
```

Usano dati temporanei e non toccano mai il tuo vault.

</details>

## Domande, problemi, idee

Apri una [segnalazione](../../issues). Per un problema di sicurezza usa invece **Security > Report a vulnerability**, così resta privato finché non è risolto. Come NSS tratta i dati è scritto nella pagina sulla [privacy](PRIVACY.md#italiano).

NSS è gratis e il suo codice è aperto alla lettura, con una sua [licenza](LICENSE). Il carattere è [Onest](https://github.com/simpals/onest) (SIL Open Font License). Cosa è cambiato in ogni versione è nelle [note di rilascio](../../releases).
