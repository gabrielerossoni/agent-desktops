# AgentDesktops: uso e limiti verificati

AgentDesktops assegna un desktop nativo Win+Tab a ciascuna attività grafica. Il nome è il titolo del lavoro fornito dall’agente: per esempio **Controllo fatture**. Il broker parte al primo comando MCP, mantiene l’assegnazione fra chiamate e client e conserva i lavori quando la connessione della chat si chiude.

## Uso ordinario

L’integrazione registrata in Codex si chiama `agent-desktops`; espone lo strumento `agent_desktop`. La skill installata e le istruzioni personali lo indicano come percorso predefinito per il lavoro grafico Windows. Una sessione Codex che ha caricato il nuovo server può avviare un’app, osservarla e controllarla senza chiedere all’utente GUID, PID o numeri dei desktop.

L’agente sceglie un’identità `activity` per il lavoro, avvia l’app con `launch` e conserva la `lease` restituita. `label` contiene il nome del lavoro e diventa il nome esatto del desktop. I browser Chromium ricevono un profilo dedicato se non ne viene specificato uno.

Avvio e controllo restano in background: il broker non porta l’utente sul desktop del lavoro e non attiva finestre personali. Il suo adattatore blocca i cambi di desktop programmatici per impostazione predefinita. L’utente sceglie quando osservare con Win+Tab. Anche i processi console usati come supporto vengono avviati senza finestra console. Le applicazioni qualificate sono protette prima della visualizzazione; launcher e processi condivisi non costituiscono un ripiego consentito.

L’utente visita i desktop con Win+Tab e torna al proprio lavoro: la visita mantiene attivo l’agente. Un bagliore azzurro sfumato circonda il monitor del desktop assegnato; una barra azzurra centrata in alto indica che Codex sta usando quel desktop. L’aspetto segue la foto dell’indicatore originale Computer Use fornita dall’utente il 6 dicembre. Clic sulla barra o **Esc** mettono in pausa e liberano gli input virtuali; la barra diventa il comando per riprendere. Esc sul desktop personale non mette in pausa attività in background; Esc usato per chiudere Visualizzazione attività resta navigazione. `release` termina l’instradamento e conserva applicazioni e documenti; un desktop ormai vuoto viene rimosso quando non è quello attualmente visitato.

Le coordinate di clic e trascinamento appartengono allo screenshot dell’area client della finestra selezionata. Dopo le azioni l’agente deve osservare il risultato: una conferma di consegna non prova da sola che l’app abbia eseguito il comando.

## Come funziona

- Il broker Python usa soltanto la libreria standard. Crea desktop tramite VirtualDesktopAccessor e controlla GUID, PID, identità di creazione del processo e appartenenza della finestra prima dell’input.
- Il supervisore Rust riutilizza ProtoInput per lo stato di mouse e tastiera virtuali nei processi assegnati. Il percorso dell’agente non usa `SendInput` globale. L’hit test è relativo alla finestra del lavoro, anche quando il desktop è inattivo.
- Un supervisore indipendente trattiene il processo e i suoi figli al loro evento di creazione Windows, prima del codice applicativo, finché il guard nativo è armato. Nasconde tramite DWM le finestre prima della visualizzazione e le rende visibili solo dopo l’assegnazione. Le finestre interne e i helper che l’app lascia nascosti non vengono promossi a finestre dell’utente.
- Il bagliore e la barra sono finestre non attivanti possedute dall’applicazione: scompaiono insieme al suo desktop. Il perimetro è trasparente al clic, con centro completamente trasparente. Il bitmap viene riutilizzato finché geometria o stato non cambiano. Le finestre dell’indicatore usano WDA_EXCLUDEFROMCAPTURE: le catture normali non mostrano l’indicatore, come nell’originale. Il comando Esc usa un osservatore passivo: non registra i tasti e non blocca né reinietta input; l’azione viene validata sul desktop attivo.
- Il server stdio parla con un broker persistente attraverso una pipe locale autenticata. La lista pubblica non espone le lease di controllo. Un errore dopo l’acquisizione restituisce al chiamante la propria lease per poter ispezionare o rilasciare il lavoro.

Non vengono create VM, sessioni RDP, driver di mouse/tastiera o repository Git.

## Collegamento con Computer Use

La skill Windows Computer Use documenta `@oai/sky`, UI Automation, SendInput e Windows.Graphics.Capture. Non documenta un punto di estensione per sostituire il suo trasporto con quello di AgentDesktops. Il runtime originale resta disponibile e invariato.

AgentDesktops è quindi un percorso MCP dedicato, scelto dalle istruzioni e dalla skill dell’agente. Non è un’intercettazione universale delle chiamate `sky` e non limita gli altri strumenti autorizzati di Codex. Per questa esperienza le azioni grafiche devono passare da `agent_desktop`.

Il comando MCP registrato è stato collaudato davvero attraverso più processi client stdio, con avvio, cattura inattiva, clic, testo, pausa, ripresa e rilascio. Il collaudo aggiuntivo con una sessione effimera di Codex CLI si è fermato prima dell’esecuzione: l’account ha rifiutato il modello configurato `gpt-6.1-sol` (`model_not_in_accessible_catalog`). Non è stato cambiato il modello né alcun permesso o hook. Questa prova non certifica quindi il comportamento del modello dentro la CLI o l’instradamento del runtime originale Computer Use.

Una chat già aperta può usare il client JavaScript locale autenticato senza riavviare Codex. Il client collega il lavoro all’identità reale della chat e ritrova la lease dopo una riconnessione. La prova reale da questa chat ha verificato apertura, clic, testo, cattura inattiva, riconnessione e rilascio. Il servizio installato parte senza finestre all’accesso Windows.

## Recupero e compatibilità

Dopo un riavvio del broker le applicazioni e i desktop vengono conservati e i lavori si recuperano **in pausa**. Osservarli mantiene la pausa; la ripresa è esplicita e riaggancia i guard prima dell’input. Una lease errata, un processo sostituito, una finestra chiusa o spostata fuori dal desktop assegnato bloccano il comando. Un’azione dall’esito incerto va osservata prima di ripeterla.

Le prove reali coprono due applicazioni Win32 concorrenti, Brave con profilo separato, cattura su desktop inattivi, digitazione durante le visite e trascinamento nel browser durante il cambio desktop. L’avvio invisibile è stato provato con eseguibili x64 e x86 che cercano esplicitamente di mostrarsi e attivarsi. Il test campiona l’area nota della finestra di prova e controlla l’aggancio prima del primo show; non è una dimostrazione matematica di assenza di flash in qualsiasi app Windows.

Il test dell’indicatore usa un canvas scuro proprio, a schermo intero, per non catturare contenuti personali. Verifica visibilità sul desktop assegnato, esclusione dalle catture, trasparenza al clic e assenza di ridisegni continui. La richiesta Esc viene provata attraverso lo stesso messaggio locale usato dall’osservatore, con controlli separati sui desktop personale e assegnato. L’anteprima disabilita temporaneamente l’esclusione soltanto per le due finestre dell’indicatore di prova. Il colore fotografato dipende dalla fotocamera e dal monitor: la corrispondenza è visiva, non una certificazione pixel per pixel.

Riferimento API per l’esclusione dalle catture: [Microsoft — SetWindowDisplayAffinity](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity).

Avviare l’eseguibile grafico effettivo. I figli x64/x86 sono ora protetti prima dell’esecuzione, ma app a istanza singola che riusano processi personali, app elevate/protette, Shell condivisa e applicazioni che sospendono il rendering richiedono qualificazione specifica. Il broker rifiuta finestre fuori scope e non ripiega sull’input globale. Non è stata certificata la compatibilità universale, la colorazione diretta delle miniature native Win+Tab o la separazione di qualsiasi input hardware fisico in ogni applicazione.

I desktop Win+Tab organizzano finestre della stessa sessione Windows. L’isolamento qui realizzato riguarda il percorso grafico dei lavori e i processi consentiti; non crea un nuovo confine dei permessi Windows.

## File e manutenzione

| Percorso | Contenuto |
|---|---|
| `agentdesktops/` | Broker, server MCP, guard e indicatore |
| `target/release/protoinputmultiplex.exe` | Supervisore modificato e ottimizzato |
| `bin/agentdesktops/` | Guard e host x64/x86 |
| `.tools/upstream-runtime/runtime/` | Backend nativo qualificato dell’upstream |
| `.tools/downloads/VirtualDesktopAccessor.dll` | Accesso ai desktop di Windows |
| `skills/agent-desktops/` | Sorgente della skill installata |
| `data/agentdesktops/` | Stato locale, profili dedicati, log e backup privati |
| `data/agentdesktops/acceptance/` | Ricevute e immagini delle sole app di prova |
| `UPSTREAM.json` | Origine, revisioni e hash degli artefatti |

`scripts/register-codex.ps1` aggiorna soltanto la tabella MCP di AgentDesktops e la sua skill; salva un backup prima di una modifica e verifica che gli altri valori TOML siano identici. È idempotente. Il backend è già preparato in questa copia; i toolchain Rust/LLVM sono locali al progetto e non cambiano il PATH di sistema.

Comandi dalla cartella del progetto:

```powershell
python agentdesktops-mcp.py --status
python scripts/register_codex.py --check
python -m unittest discover -s agentdesktops/tests -p 'test_*.py'
.\scripts\build-agentdesktops.ps1 -Tests
.\scripts\build-agentdesktops.ps1 -Release
.\scripts\build-launch-guard.ps1
```

`python agentdesktops-mcp.py --stop` arresta il broker e lascia i lavori in pausa. Usarlo quando le attività possono essere sospese. Le prove `live_*` aprono esclusivamente fixture proprie su desktop inattivi. Il comando `scripts/verify-agentdesktops.ps1 -Live` esegue per impostazione predefinita soltanto controlli in background: non visita né ripristina desktop e non cattura lo schermo personale. Le verifiche visive in primo piano e delle visite si eseguono soltanto dopo una richiesta esplicita dell’utente, con l’opzione separata `-VisitDesktops`; il percorso MCP ordinario non espone comandi di navigazione.

I sorgenti originali e le licenze restano nella copia locale. Il README originale è conservato in `README.upstream.md`. `SOURCE_FILES.sha256.json` descrive l’importazione iniziale, non gli hash dei sorgenti dopo le modifiche locali.
