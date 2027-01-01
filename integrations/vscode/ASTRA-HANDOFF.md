# BezzBrainOS — 1.0.0 stabile locale

Il core e il VSIX hanno versione 1.0.0. Per installarli nel profilo desktop segui la [guida italiana](INSTALLAZIONE.md). Per le prove sulla build installata e le verifiche ancora aperte consulta la [checklist](ASTRA-ACCEPTANCE.md). Il controllo di versione avviene prima dell'avvio di Python. Setup rifiuta una selezione remota o priva dell'archivio predefinito.

Il pacchetto completo si trova in `dist/BezzBrainOS-1.0.0.zip` nella cartella dell'estensione. Gli artefatti locali sono esclusi da Git. Nessuna pubblicazione. Conservare una copia privata dei dati prima dell'aggiornamento.

## Storico della candidata 1.0.0-rc.2

La RC2 consolida la RC1. La [checklist](ASTRA-ACCEPTANCE.md) riporta i risultati separati per ambiente e versione.

- Il Planner lega ogni conferma alla revisione persistente del piano. Due installazioni indipendenti partono con revisioni diverse. Una modifica seguita dall'operazione inversa non rende nuovamente valida la vecchia anteprima. In caso di errore SQLite ripristina insieme piano e revisione.
- La chat ordinaria tiene locali le righe che iniziano con `/`, anche in presenza di refusi. I comandi si eseguono nel terminale o tramite le azioni della barra laterale.
- Un filtro non valido nella libreria interrompe la richiesta. Gli esercizi riconoscono sigle di due lettere e termini italiani anche senza accenti.
- VS Code raccoglie separatamente data e titolo. Il test desktop ora è ripetibile dal repository.

## Implementazione della RC1

Il passaggio ad Astra è avvenuto. La richiesta successiva ha esteso lo sviluppo a tutte le tappe della roadmap, con i test alla fine. Le istruzioni iniziali riportate più sotto sono conservate come storico.

Il riferimento operativo aggiornato è la [guida alle funzioni](../../docs/SKILLS-AND-PLANNER.md). Gli esiti Windows, i limiti e i casi ancora da verificare sono nella [checklist](ASTRA-ACCEPTANCE.md).

| Tappa | Implementazione | Verifica principale |
|---|---|---|
| 0.19 | Revisione IDE, conferme booleane, precisione dei timestamp e categorie con spazi | Invalidazione delle anteprime e ciclo di vita della memoria |
| 0.20 | Esercizi locali, quiz, flashcard e lezioni | Da importazione riservata a quiz con fonte e contesto isolato |
| 0.21 | Ricerca nelle fonti importate, confronto, analisi di un'idea, interviste ed economia unitaria | Fonti distinte, rifiuto di confronti senza prove sufficienti e arrotondamento del punto di pareggio |
| 0.22 | Agenda, obiettivi e avanzamento | Persistenza tra terminale e VS Code e gestione delle scadenze |
| 0.23 | Attività associate, ricorrenze e piani per studio, ricerca e impresa | Modifica concorrente, recupero scadenze e annullamento atomico in caso di errore |
| 1.0 | Candidata integrata, VSIX e verifica dei flussi | Suite, benchmark, Extension Development Host, installazione isolata e provider reale |

Il piano è locale e condiviso tra le sessioni della stessa installazione. L'automazione crea attività e calcola le scadenze alla conferma. La ricerca usa la Knowledge Library. Non sono stati aggiunti un processo in background, accesso al web o pubblicazione sul Marketplace.

### Rilievi della revisione

- **Alta, affidabilità del provider.** P01 ha registrato due passaggi OpenCode con un trasporto che ne accetta uno. La risposta è stata respinta. Il limite dell'agente ora coincide con il verificatore. Il test di regressione mantiene il rifiuto di trascrizioni con più passaggi.
- **Media, conferma.** Nel core anche valori come la stringa `false` potevano superare alcuni controlli di conferma. Le operazioni interessate accettano solo il booleano `True`. Il bridge applicava già la verifica tipizzata.
- **Media, anteprime.** Dopo una modifica del catalogo l'interfaccia poteva mantenere visibile un'autorizzazione obsoleta. L'host ora la rimuove e il core continua a ricontrollare le fonti. Le modifiche alle memorie hanno timestamp con precisione al microsecondo.
- **Ordinaria, documentazione e uso.** Aggiornate roadmap, architettura e guida comandi sulla revisione IDE. I filtri documentali del terminale accettano categorie tra virgolette.

La revisione si è concentrata sui flussi e sui punti di integrazione. Restano da verificare il comportamento su altri sistemi operativi, i dialoghi manuali e l'escalation reale a un worker. Nessuna pubblicazione effettuata.

---

## Passaggio iniziale del ciclo 0.19 (storico)

Preparato il 2027-01-01. Analisi locale del repository, senza chiamate provider.

## Decisione consigliata

**Consolidare e validare il ciclo v0.19 prima di iniziare v0.20.**
La release dichiarata è 0.19.5. Memoria strutturata, recupero revisionato,
riconoscimento delle dichiarazioni, Knowledge Library, gestione IDE e audit
locale sono presenti. La roadmap lascia aperta l'accettazione desktop e il
consolidamento v0.19. I test verdi costituiscono una buona base per la revisione;
non attestano il funzionamento del desktop, del provider reale o degli altri OS.

Il prossimo incremento funzionale previsto è **University & Learning Skills**.
Dopo il consolidamento, proporre un primo caso d'uso limitato: domande di
autoverifica su estratti di un documento didattico scelto e revisionato.
Questa è una proposta di scope, non una funzionalità già implementata né una
decisione di release. Riutilizzare Knowledge Library e consenso esistenti prima
di introdurre nuovi schemi, agenti o dipendenze.

## Baseline verificata

| Voce | Evidenza locale |
|---|---|
| Root Git | `C:/Users/ribez/Documents/BezzBrainOS` |
| Cartella iniziale della sessione | `integrations/vscode` |
| Branch | `main` |
| HEAD | `f63d6e6105750164512aebff55cbcba2153f5b77` |
| Versione core / estensione | `0.19.5` / `0.19.5` |
| Working tree iniziale | Pulito, secondo `git status --porcelain=v1` |
| Ambiente | Windows, Python 3.12.0 nella `.venv`, Node v22.22.0 |
| Python | 271 test, esito OK, 3 skip; 48.554 s |
| Node | 91 test superati, 0 falliti, 0 skip |
| Benchmark contesto | 4 scenari completati, exit code 0 |

Gli skip Python riguardano il controllo dei permessi di esecuzione POSIX e i
due smoke test del launcher POSIX. `pypdf` è presente nell'ambiente osservato.
Il benchmark produce rispettivamente 5479, 5461, 7609 e 10096 caratteri di
prompt, con 1, 1, 2 e 4 turni inclusi. Sono misure sintetiche locali, non
valutazioni della qualità delle risposte o del consumo effettivo del provider.

Non sono stati verificati lo stato remoto di GitHub/CI, il pacchetto VSIX,
il desktop reale, il provider, macOS o Linux. Nessun commit, push o staging.
Nessuna inizializzazione, migrazione o apertura dei database personali.

## Mappa per la revisione

I percorsi seguenti sono relativi alla root del repository.

| Area | Punti di ingresso | Cosa verificare |
|---|---|---|
| Contratti e direzione | `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/PROJECT-STRUCTURE.md` | Capacità effettive, promesse e validazione ancora aperta |
| Sessioni e autorizzazione | `bezzbrainos/runtime/core.py`, `cloud_policy.py`, `context_optimizer.py` nella stessa directory | Consenso, isolamento, contesto uguale per router/worker, limiti prima di ogni tentativo |
| Quota e modelli | `bezzbrainos/runtime/adaptive_quota.py`, `model_registry.py`, `bezzbrainos/storage/usage_ledger.py` | Contatori locali, modelli sconosciuti, fallimenti e tetti di escalation |
| Provider e streaming | `bezzbrainos/providers/`, `cloud-workspace/` | Identità di sessione/modello, risposta finale verificata, annullamento, nessun retry implicito |
| Memoria | `bezzbrainos/storage/personal_memory.py`, `memory_discovery.py`, `memory_retrieval.py`, `memory_quality.py` | Provenienza, duplicati, snapshot, cancellazione e invalidazione della freshness |
| Documenti | `bezzbrainos/storage/document_import.py`, `knowledge.py`, `knowledge_review.py` | Limiti parser, visibilità, refresh atomico, riferimenti e blocco delle conversazioni collegate |
| Trasporto IDE | `bezzbrainos/ide_bridge.py`, `bezzbrainos/library_bridge.py`, `integrations/vscode/bridge.js` | JSONL tipizzato e limitato, lock, errori, digest ricostruito dal core |
| UI IDE | `integrations/vscode/extension.js`, `library_ui.js`, `media/chat.js` | Stato in memoria, scadenza, sessione/installazione, conferme native, testo inerte |
| Coding controllato | `integrations/vscode/edit_review.js`, `workspace_context.js`, `autonomous_context.js`, `git_context.js` | Versione documento, uso singolo, percorso locale, snapshot esatto e test task scelto dall'utente |
| Verifica | `tests/`, `integrations/vscode/test/`, `.github/workflows/tests.yml` | Casi negativi, test di integrazione e differenza fra mock e accettazione reale |

## Evidenze e punti da approfondire

1. **Consolidamento ancora aperto — priorità alta.** `docs/ROADMAP.md` e
   `docs/releases/v0.19.5.md` distinguono implementazione e accettazione.
   Eseguire la checklist allegata e conservare un resoconto sintetico per caso.
   Non dichiarare una release validata solo perché le suite passano.
2. **Documentazione incoerente — confermato, priorità ordinaria.** La riga
   v0.19.2 della roadmap e la sezione “Reviewed declaration discovery” di
   `docs/ARCHITECTURE.md` indicano la UI IDE come rinviata. Il dispatch in
   `ide_bridge.py`, `library_ui.js`, `test/library_ui.test.js` e la guida
   `docs/PERSONAL-MEMORY.md` includono invece la revisione tramite dialoghi nativi.
   Chiarire lo stato storico v0.19.2 e il completamento successivo, senza
   attribuire retroattivamente nuove capacità a una vecchia release.
3. **Revisione approfondita ancora necessaria.** Sono stati letti i flussi
   principali e i test; questa preparazione non è una revisione completa di
   ogni riga. Controllare soprattutto le mutazioni fra preview e invio,
   sessioni/installazioni cambiate durante dialoghi asincroni, lock CLI/IDE,
   snapshot obsoleti e fallimenti a metà refresh/cancellazione. Queste sono
   aree da verificare, non difetti già dimostrati.
4. **Manutenibilità — valutazione successiva.** Il core, il dispatcher CLI e
   il controller IDE accentrano molti flussi. Valutare estrazioni piccole solo
   quando aiutano una correzione concreta; evitare un refactoring esteso prima
   della validazione della base.

## Ordine di lavoro per Astra

1. Rileggere istruzioni locali, questo documento, architettura e roadmap.
   Registrare HEAD e stato attuali: potrebbero essere cambiati dal baseline.
   Aprire la root BezzBrainOS come workspace per poter lavorare anche sul core;
   in questa sessione le scritture erano limitate a `integrations/vscode`.
2. Revisionare core, storage, provider, bridge, UI e test. Per ogni rilievo
   indicare gravità, file/riga, trigger riproducibile, impatto e prova sintetica.
   Separare bug dimostrati, lacune di verifica e miglioramenti facoltativi.
3. Correggere prima i bug che compromettono dati, consenso o correttezza, con
   regressioni sintetiche mirate. Conservare API, percorsi dati e compatibilità.
   Aggiornare le incoerenze documentali confermate.
4. Ripetere i controlli pertinenti dopo le modifiche, poi le suite complete
   prima di chiudere. Svolgere o far svolgere l'accettazione desktop separata.
   Non usare dati personali per fixture o trascrizioni dei risultati.
5. Se rimangono blocchi, consegnare rilievi e riproduzioni prima di espandere
   le funzionalità. Se il consolidamento passa, definire il contratto del primo
   skill didattico v0.20: input, output, fonti, consenso, budget e casi negativi.

## Vincoli da mantenere

- Nessun commit, push, tag o staging: la pubblicazione verrà decisa alla fine.
- Preservare modifiche dell'utente; nessun reset o pulizia distruttiva.
- Non inizializzare o migrare l'installazione esistente; usare store temporanei.
- Nessuna lettura o condivisione automatica di `data/`, credenziali o progetti privati.
- Nessuna nuova chiamata cloud per audit, ranking o test sintetici.
- Routing per richiesta, massimo una escalation consentita, nessun retry automatico.
- Le richieste con evidenza revisionata restano one-shot Luna e non riutilizzabili
  automaticamente nella cronologia cloud. Non trasformarle in richieste Astra.
- Per modelli e provider distinguere il catalogo locale dalle capacità reali:
  non cambiare identificativi o pesi senza riscontro e task specifico.
- Non modificare artwork o dipendenze senza necessità dimostrata.

## Prompt pronto per la nuova sessione

> Lavora su BezzBrainOS dalla root del repository. Leggi
> `integrations/vscode/ASTRA-HANDOFF.md` e `ASTRA-ACCEPTANCE.md` nella stessa
> directory, poi architettura e roadmap. Esegui una revisione completa di core,
> storage, privacy/consenso, quota/routing, provider/streaming, bridge, estensione
> e test. Riproduci i rilievi con dati sintetici e correggi i difetti dimostrati
> con modifiche circoscritte e test pertinenti. Chiudi il consolidamento v0.19
> prima di sviluppare le funzionalità universitarie v0.20; per queste prepara
> prima un contratto di MVP basato sulla Knowledge Library esistente. Mantieni
> i vincoli del documento. Non effettuare commit, push, tag o staging. Nel
> resoconto distingui verifiche automatiche, accettazione reale e parti ancora
> non verificate; indica file modificati e rischi residui.

Questo documento prepara il passaggio: non avvia GPT Astra e non seleziona un
modello nella conversazione corrente. `/cloud astra` nell'applicazione autorizza
un tetto di escalation; non equivale a selezionare Astra per questa revisione.

Riferimenti: [roadmap](../../docs/ROADMAP.md),
[architettura](../../docs/ARCHITECTURE.md),
[guida IDE](../../docs/VSCODE-INTEGRATION.md),
[checklist operativa](ASTRA-ACCEPTANCE.md).
