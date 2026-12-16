# AgentDesktops

Leggi PROGETTO.md e UPSTREAM.json prima di lavorare sul codice.

- L'utente vuole desktop Win+Tab nativi, assegnati automaticamente ai lavori Codex, con input virtuali indipendenti e indicatore blu. Usa questo flusso come obiettivo di prodotto.
- Questa cartella contiene una copia locale dei sorgenti ProtoInputMultiPlex e del backend ProtoInput. Preserva licenze e attribuzioni. SOURCE_FILES.sha256.json descrive i file al momento dell'importazione.
- L'utente ha chiesto una copia di file. Evita clone, fork, inizializzazione Git, remoti e pubblicazioni senza una successiva richiesta. I riferimenti Git negli script originali vanno valutati nel contesto di questa copia priva di metadati Git.
- Il 6 dicembre 2026 l'utente ha autorizzato esplicitamente Git, la creazione di gabrielerossoni/agent-desktops privata e il push dopo controllo dei segreti. Questa autorizzazione supera il precedente vincolo. Profili, dati, strumenti locali, binari e prove grezze restano esclusi; mantenere licenze e attribuzioni upstream. Non rendere pubblica la repository senza richiesta.
- Il 5 dicembre 2026 l'utente ha richiesto la realizzazione completa. Sono ora in scope implementazione, build, attivazione degli hook sui bersagli di prova, integrazione e collaudi. Preservare le finestre personali.
- Parti dal collaudo di input e cattura su un desktop Win+Tab inattivo. Mantieni come condizioni di accettazione la continuità del lavoro dell'utente e l'appartenenza di tutte le azioni al lavoro assegnato.
- L'integrazione con la skill Computer Use deve essere dimostrata sul vero ingresso Codex. Un server MCP o un'istruzione nel prompt, da soli, non dimostrano l'instradamento del runtime nativo.
- Preserva configurazione, permessi, hook e scelte dell'utente. Usa i workflow già configurati quando pertinenti. Scegli nomi di branch descrittivi se l'utente richiederà in seguito Git.
- L’utente può cambiare desktop con Win+Tab o le scorciatoie, osservare in diretta un agente e tornare al proprio lavoro mentre l’agente continua. La navigazione e l’osservazione mantengono attiva l’esecuzione. Il passaggio al controllo manuale richiede un gesto esplicito. Collaudare questa continuità anche durante digitazione e trascinamento, senza interferenze tra input fisici e virtuali.

- Se AgentDesktops non riesce a usare l’app o il runtime non è disponibile, spiega il motivo e chiedi se puoi usare Computer Use sul desktop personale per quella attività, avvisando che può muovere mouse e tastiera. Attendi una risposta affermativa; nessun passaggio automatico. Dopo il consenso rilascia/sospendi l’input virtuale prima di usare la skill Computer Use, conservando documenti e approvazioni native. Il cambio di desktop da parte dell’utente resta osservazione.
