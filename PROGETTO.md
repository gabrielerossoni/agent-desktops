# AgentDesktops

Stato attuale e confini verificati: [Guida AgentDesktops](docs/AGENTDESKTOPS.md). Le sezioni seguenti conservano la specifica di progetto e le prove richieste.

## Esperienza da realizzare

Aprendo Visualizzazione attività di Windows, l’utente vede il proprio desktop e i desktop dedicati ai lavori degli agenti. La prima attività grafica riceve automaticamente un desktop, ad esempio “Controllo fatture”. La seconda attività riceve un altro desktop. Il desktop assegnato viene evidenziato in blu e conserva finestre, mouse virtuale, tastiera virtuale e stato del lavoro. L’utente continua a usare le proprie applicazioni senza perdere battute, focus o controllo del puntatore.

Il desktop diventa l’unità di lavoro dell’agente. L’assegnazione deve avvenire al primo comando grafico e restare stabile tra comandi, riconnessioni e processi temporanei. Gli agenti che lavorano soltanto su file, shell o API non richiedono un desktop. La gestione dei dispositivi virtuali e dei processi deve essere automatica durante l’uso ordinario.

L’utente può passare liberamente tra il proprio desktop e quelli degli agenti usando Win+Tab o le scorciatoie di Windows e guardare in diretta cosa fanno. Aprire Visualizzazione attività, entrare nel desktop di un agente, muovere il puntatore fisico per osservare o tornare a un altro desktop deve lasciare proseguire il lavoro, mantenendo assegnazione, sequenza delle azioni e stato dei dispositivi virtuali. Questo comportamento vale anche mentre l’agente sta digitando, trascinando o interagendo con un dialogo.

L’osservazione è la modalità predefinita. Il controllo manuale inizia con una richiesta esplicita dell’utente. Il gestore sospende allora le azioni dell’agente e libera eventuali tasti o pulsanti virtuali mantenuti premuti. Quando l’utente restituisce il controllo, il lavoro riprende dalla schermata attuale. La sola navigazione tra desktop non deve essere interpretata come richiesta di pausa o di controllo manuale.

Il prodotto usa i desktop virtuali nativi di Windows. Le VM e le sessioni RDP aggiuntive sono escluse dal requisito dell’utente. Il nome provvisorio scelto per la cartella è AgentDesktops.

## Base importata

La copia dei sorgenti scelta è [ProtoInputMultiPlex](https://github.com/KTheMan/ProtoInputMultiPlex), revisione `3d2e41191e8a6fce58f9b00cb16008444c548421`. Il backend nativo [ProtoInput](https://github.com/Ilyaki/ProtoInput), revisione `dd29bf8d22349605d0e1950c1c5dc4893d72670e`, è incluso in `vendor/ProtoInput` come normali file. Entrambi provengono da archivi ZIP delle revisioni indicate. La cartella è una copia locale priva di metadati Git e di collegamenti remoti Git. Licenze, attribuzioni, lockfile, patch e documentazione originali sono conservati.

Questa base comprende utenti virtuali, instradamento verso processi assegnati, cursori, impostazioni della tastiera, un’interfaccia Rust e un server MCP. Il backend intercetta nei processi selezionati le API per stato della tastiera, posizione del cursore e focus. La sua cattura per finestra usa anche PrintWindow, la cui riuscita dipende dalla collaborazione dell’app. L’integrazione Win+Tab e l’esecuzione affidabile su desktop inattivi sono lavoro da realizzare.

Le dipendenze Cargo rimangono descritte nel lockfile. Ouroboros UI è una dipendenza Git fissata alla revisione originale e verrà recuperata da Cargo durante una futura build. Il backend nativo richiede Rust 1.92+, Visual Studio C++ Build Tools, Windows SDK e ATL secondo i documenti upstream. Gli script upstream sono conservati, incluso il testo storico che suggerisce l’inizializzazione del submodule. In questa copia il backend è già materializzato. Prima di eseguire la build, verificare gli usi di Git negli script di applicazione delle patch e adattare solo quelli che richiedono metadati del repository.

## Architettura proposta

Il percorso completo da costruire è il seguente.

```text
Chat / attività Codex
        |
Adattatore Computer Use per AgentDesktops
        |
Gestore delle attività e delle assegnazioni
        |
        +-- Desktop Win+Tab A -- finestre/processi A -- input virtuali A
        |
        +-- Desktop Win+Tab B -- finestre/processi B -- input virtuali B
```

### Gestore dei desktop

Un broker locale conserva la relazione tra identificatore del lavoro, GUID del desktop, utenti virtuali e processi posseduti. Il PID è soltanto uno dei dati di verifica. Creazione, spostamento delle finestre e nomi dei desktop sono gestiti da un adattatore Shell. [VirtualDesktopAccessor](https://github.com/Ciantic/VirtualDesktopAccessor) è il primo candidato da studiare per questo componente, mantenendo separate le dipendenze dalla build di Windows. I suoi sorgenti non sono inclusi nella copia iniziale.

Il gestore segue anche nuove finestre, dialoghi e processi figli. Per applicazioni che riusano un processo già aperto, deve richiedere un’istanza realmente separata o segnalare l’incompatibilità. Il processo Explorer condiviso, i renderer e i dialoghi richiedono regole esplicite di appartenenza. Agganciare un processo condiviso senza verificarne l’uso rischia di coinvolgere le finestre personali.

### Dispositivi e focus virtuali

Riutilizzare il motore ProtoInput per mantenere lo stato di cursore e tastiera del singolo agente nei processi destinatari. Indagare l’intercettazione delle API di focus e input già presenti per ottenere azioni affidabili anche quando il desktop assegnato è inattivo. Il passaggio da dimostrare è che input, focus simulato, finestre secondarie e rilascio dei tasti restino corretti senza attivare quel desktop.

Il broker verifica l’assegnazione prima di ogni azione e rifiuta HWND scaduti, appartenenze cambiate e richieste di vecchie assegnazioni. L’appartenenza a un desktop non costituisce da sola un confine dei permessi Windows. Il controllo limitato al desktop va imposto in tutti gli ingressi grafici dell’agente. Gli altri strumenti di Codex mantengono le autorizzazioni approvate dall’utente.

La visita dell’utente al desktop dell’agente deve mantenere separati gli input fisici di navigazione e osservazione dagli input virtuali del lavoro. Verificare che i modificatori fisici usati per cambiare desktop, il movimento del puntatore e l’apertura di Win+Tab non alterino la digitazione o i trascinamenti virtuali. Se il runtime Computer Use applica una pausa automatica al rilevamento dell’input fisico, l’adattatore deve gestire questa politica attraverso un’integrazione supportata e rispettando i controlli dell’utente. La continuità dell’osservazione deve essere dimostrata sul percorso Codex completo.

### Vista dell’agente

L’agente deve ricevere immagini aggiornate delle proprie finestre, con geometria coerente e cursore virtuale. Cattura di una finestra coperta e cattura di una finestra su un desktop inattivo devono essere misurate separatamente. Una composizione delle finestre può presentare all’agente un unico piano di lavoro, ma deve rispettare ordine, dialoghi, DPI e coordinate. Un frame congelato deve produrre uno stato riconoscibile.

Un’immagine composta non rende automaticamente interagibili taskbar e menu della Shell. Definire quali funzioni della Shell sono esposte dal broker e quali superfici devono essere catturate e controllate realmente. Verificare anche la sospensione del rendering delle app su desktop inattivi.

### Integrazione con Computer Use

Il punto di ingresso desiderato dall’utente resta una normale richiesta grafica a Codex. L’adattatore risolve l’attività, acquisisce il desktop e inoltra osservazione, clic, digitazione e trascinamento al motore locale. L’agente non deve scegliere manualmente GUID, processi o dispositivi per ogni comando.

La skill Computer Use Windows installata documenta @oai/sky, SendInput, UI Automation e Windows.Graphics.Capture. Non è stato verificato un punto di estensione supportato per instradare quelle chiamate al nostro broker. La skill, il runtime e il server MCP hanno ruoli distinti. Una nuova istruzione testuale da sola non cambia la destinazione degli input del runtime.

Nel prototipo, usare il server MCP già presente come ingresso controllato. In parallelo verificare l’integrazione supportata disponibile nella versione Codex installata e progettare l’adattatore. Dichiarare esattamente quando il flusso richiede ancora l’uso esplicito dello strumento AgentDesktops. Evitare di presentarlo come integrazione nativa già ottenuta.

### Evidenziazione blu

L’effetto richiesto è che il desktop assegnato si riconosca immediatamente in Win+Tab, come nel disegno dell’utente. Studiare prima se un indicatore non attivante sul desktop dell’agente compare correttamente nella miniatura di Visualizzazione attività. Misurare se la Shell lo include o lo omette. La colorazione diretta del bordo della miniatura nativa richiede uno studio separato delle possibilità della Shell.

L’indicatore deve mostrare almeno il nome del lavoro e lo stato attivo, sospeso o in attesa dell’utente. Evitare un pannello di configurazione che sostituisca il normale flusso Win+Tab. Se la Shell impedisce la resa esatta, documentare il limite e discutere una variante con l’utente prima di cambiare l’esperienza richiesta.

## Prima implementazione verificabile

1. Riprodurre il controllo di due applicazioni di prova attraverso due utenti virtuali della base importata. Conservare evidenza che il puntatore e la digitazione fisici dell’utente continuino a funzionare. Eseguire anche un test negativo sul processo sbagliato.
2. Spostare una delle app su un desktop Win+Tab inattivo e ripetere screenshot, clic, testo, trascinamento e dialogo. Questa è la prova centrale del nuovo prodotto. In caso di errore, individuare quale parte di rendering, input o focus va estesa nel codice nativo.
3. Collegare un lavoro reale Codex al broker. La prima azione acquisisce il desktop e le successive lo riutilizzano. Verificare dal vero ingresso Codex, inclusa la riconnessione. Il successo del test diretto del motore copre soltanto il motore.
4. Automatizzare avvio e collocamento delle finestre senza interruzioni sul desktop personale. Aggiungere gestione dei figli, dialoghi e app a istanza singola.
5. Realizzare la presentazione Win+Tab e l’indicatore blu. Mentre l’agente esegue una sequenza verificabile di digitazione, clic e trascinamento, passare ripetutamente tra il desktop personale e quelli degli agenti, aprire Win+Tab e osservare il lavoro in diretta. Verificare che il lavoro continui senza pause introdotte dal gestore, comandi persi, modificatori contaminati, ripartenze o riassegnazioni. Ripetere con due agenti concorrenti. Collaudare separatamente richiesta esplicita di controllo manuale e restituzione del controllo.
6. Eseguire due lavori reali concorrenti mentre l’utente scrive e cambia finestra sul proprio desktop. Includere riavvio del broker, chiusura di un’app, chiusura di un desktop e comandi tardivi di un vecchio lavoro. Le finestre personali e le battute dell’utente devono rimanere corrette.

L’ordine di sviluppo concentra la prima prova sulla parte nuova più rischiosa e permette di estendere il backend in base ai problemi osservati. La compatibilità con applicazioni aggiuntive va ampliata attraverso risultati ripetibili. La dimostrazione con due finestre di prova non certifica qualsiasi app Windows.

## Mappa del codice da cui partire

| Area | Sorgenti esistenti |
|---|---|
| Trasporto e comandi MCP | `crates/protoinputmultiplex/src/mcp.rs` |
| Collegamento agenti e interfaccia | `crates/protoinputmultiplex/src/gui_agent_broker.rs`, `agent_runtime.rs` |
| Instradamento | `crates/protoinputmultiplex/src/routing_engine.rs`, `crates/mux-core/src/routing.rs` |
| Destinatari e identità dei processi | `crates/mux-windows/src/keyboard_focus.rs`, `targets.rs` |
| Cattura per finestra | `crates/mux-windows/src/target_capture.rs` |
| Cursori e overlay | `crates/mux-windows/src/app_cursor.rs`, `overlay.rs` |
| Collegamento al backend | `crates/mux-windows/src/protoinput.rs` |
| Focus e input intercettati | `vendor/ProtoInput/src/ProtoInput/ProtoInputHooks` |
| Preparazione del backend | `scripts/build-backend.ps1`, `patches/` |

## Stato della preparazione del 5 dicembre 2026

I sorgenti e il backend sono stati scaricati da revisioni fissate e copiati come file locali. UPSTREAM.json riporta provenienza e hash degli archivi. SOURCE_FILES.sha256.json conserva l’inventario dei sorgenti importati per verificare la copia.

È stata svolta una lettura mirata di licenze, struttura, script di build, trasporto MCP, destinatari della tastiera, cattura per finestra e hook nativi. La copia contiene anche librerie e binari già presenti negli archivi upstream. Questa preparazione non li ha eseguiti. La revisione è preliminare e non equivale a un audit completo o a una verifica in esecuzione.

La build, i collaudi sul PC, la registrazione MCP e l’integrazione Win+Tab restano da realizzare. La selezione della base indica un punto di partenza concreto per costruire il prodotto richiesto.
