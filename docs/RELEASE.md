# Runtime locale AgentDesktops 0.4.1

La candidata 0.4.1 aggiunge la negoziazione della versione MCP, quattro formati di configurazione e la copia dei soli file verificati durante l’installazione. Se PrintWindow restituisce una finestra con bordi visibili e interno uniforme, il runtime tenta una seconda cattura della stessa finestra con Windows Graphics Capture. Prima di digitare, verifica che il campo previsto sia visibile e attivo. Il pacchetto sperimentale resta privo di firma finché il produttore non dispone di un certificato attendibile. Vedi [procedura di firma e collaudo](BUILD.md#publisher-signing-and-live-qualification).

Questa versione è destinata al PC Windows 11 25H2 build 26200.9711 qualificato. Il percorso GUI è AgentDesktops tramite skill e MCP/client autenticato; non sostituisce i binari interni di Computer Use. Non modifica modelli, permessi, fiducia degli hook o altre integrazioni.

La 0.3 aggiunge UIA3, cattura WGC/PrintWindow isolata, riferimenti freschi a finestre ed elementi, policy applicazioni con hash e adattatori window/ComputerDriver. La policy locale supporta accesso a tutte le app GUI oppure grant per eseguibile: vedere [RUNTIME_API.md](RUNTIME_API.md). La policy non importa le approvazioni del runtime originale. In modalità reviewed, gli aggiornamenti cambiano hash e richiedono una nuova verifica; all_gui accetta gli aggiornamenti senza grant individuali.

## App access and consent-based fallback (0.4.0)

The local `all_gui` mode allows ordinary GUI apps and their updates without individual hash grants, while retaining explicit denies and technical isolation checks. Existing reviewed policies remain compatible. The MCP tool reports the active mode and supplies a user-consent question when an operation fails. The skill and Codex routing instructions require affirmative consent before native Computer Use operates the personal desktop; no automatic input fallback is implemented.

## Virtual pointer appearance (0.3.2)

Activities now use native Windows cursor artwork with a blue accent and the existing GPU/GDI renderer. The work title stays in the activity banner instead of covering controls beside the pointer. Virtual input, leases, keyboard focus policy and observation through Win+Tab retain their existing behavior.

This visual profile keeps application cursor observation disabled; enabling that optional observer needs separate lifecycle qualification. Owned-target acceptance covers visible native cursor rendering, acknowledged text input, pause/resume, cleanup and zero global input/navigation calls. A user changing desktops while watching is permitted and does not invalidate the test.

## Client-neutral MCP installation (0.3.1)

The `--manage install --integration mcp` mode stages and activates the runtime without changing any client's settings or skills. Use the bundled `Get-McpConfig.ps1` to export its stable absolute launcher path, then register it with your chosen local MCP client. The default installation mode remains Codex-compatible. [INSTALL.md](../INSTALL.md) covers downloads, checksums and agent-neutral setup.

Updates and rollback preserve the recorded integration mode. A fresh MCP installation after removing an older Codex installation does not offer rollback to that older Codex-only manager. Client settings registered manually are managed by the client/user; uninstall preserves them. Startup is opt-in via `--start`.

## Installazione e operazioni

L'archivio portabile include Python 3.14.10 ufficiale e il launcher senza console. Il suo SHA256 viene confrontato durante la build con il valore pubblicato da python.org. Il manifest verifica l'integrità dei file; non costituisce una firma di un editore esterno.

Da una cartella estratta:

```powershell
.\AgentDesktops.exe --manage verify
.\AgentDesktops.exe --manage install --start
```

L'installazione per utente usa `%LOCALAPPDATA%/AgentDesktops`, senza amministratore. Il launcher stabile sceglie la versione tramite `active.json`. I componenti e Python risiedono sotto `versions`; stato, profili browser, chiavi e backup sotto `state`. Un collegamento in Esecuzione automatica avvia il servizio nascosto all'accesso. Il broker parte anche al primo comando MCP. Nessuna finestra di gestione viene aperta sul desktop personale.

Per aggiornare, eseguire il comando install dall'archivio della nuova versione. I file vengono verificati e preparati prima dell'attivazione. Attività ancora aperte o in pausa bloccano l'attivazione: rilasciarle conservando i documenti. Le versioni precedenti restano disponibili. Le modifiche ai file di registrazione vengono registrate in una transazione recuperabile; eventuali modifiche contemporanee dell'utente vengono preservate e segnalate.

```powershell
& "$env:LOCALAPPDATA/AgentDesktops/AgentDesktops.exe" --manage rollback --start
```

Il rollback ripristina la versione precedente mantenendo lo stato. Per disinstallare usare `Uninstall.ps1` della distribuzione: deregistra esclusivamente il server e la skill di AgentDesktops, ripristina quanto esisteva prima dell'installazione, ferma il servizio e rimuove i soli componenti eseguibili. Documenti, profili e backup rimangono in `state`. Se la registrazione o la skill sono state modificate dall'utente, la rimozione si interrompe senza sovrascriverle.

Le applicazioni rilasciate restano aperte anche durante la rimozione. I moduli ancora caricati vengono eliminati automaticamente alla loro chiusura da una pulizia nascosta e limitata agli hash del manifest. File modificati o sconosciuti vengono preservati. La pulizia si annulla se il programma viene reinstallato. Installazione, avvio e rimozione condividono un blocco di manutenzione; una vecchia frontend usa sempre il launcher della versione attiva.

## Limiti di recupero e compatibilità

Ogni processo applicativo e figlio viene trattenuto da Windows al suo evento di creazione finché la protezione è armata. Il supervisore vive separatamente dal broker: durante un suo riavvio le nuove finestre rimangono nascoste finché possono essere assegnate. Il lavoro viene recuperato in pausa; osservare e riprendere esplicitamente.

Una protezione precaricata prima di TLS/DllMain mantiene sospeso ogni nuovo figlio fino alla conferma del supervisore. Se il supervisore muore, il figlio ancora inutilizzato viene negato e l'app principale rimane aperta; la ripresa è esplicita. I ticket falliti non vengono riutilizzati, così una conferma tardiva non può autorizzare un altro processo. Dopo 32 errori di creazione nello stesso processo occorre salvare e riavviare quell'app.

Se il motore nativo viene ucciso dopo l'aggancio, lo stato non confermato viene messo in quarantena. L'app rimane aperta ed è catturabile in sola lettura. Salvare i documenti, rilasciare il lavoro e riavviare l'app interessata: il programma non cancella marcatori di sicurezza e non chiude documenti automaticamente.

Sono qualificati fixture Win32 x64/x86 e Brave. App elevate/protette, finestre speciali, processi condivisi, UWP e applicazioni che delegano a istanze personali richiedono un adattatore e prove dedicate: non vengono considerate supportate per deduzione. I desktop nativi condividono la sessione e l'audio di Windows; non sono un confine di sicurezza contro codice ostile né garantiscono audio separato.

Gli avvisi ripetuti rilevati durante il collaudo provenivano dal campo EDIT di prova senza scorrimento orizzontale: rifiutava i caratteri oltre la larghezza visibile. Il fixture corretto accetta testi lunghi e il collaudo verifica ogni aggiornamento prima di continuare. Non viene modificato il volume del sistema. Le intercettazioni locali MessageBeep/Beep coprono quelle API esplicite; non equivalgono a isolare tutti i suoni di Windows.

## Riproduzione delle verifiche

La build usa toolchain locali fissate, archivi sorgente senza Git e Python verificato. `release-manifest.json`, `UPSTREAM.json`, `SOURCE_FILES.sha256.json` e `corresponding-source.zip` conservano provenienza e hash. Le ricevute personali dei test rimangono fuori dalla distribuzione, in `data/agentdesktops/acceptance` nel progetto di sviluppo.
