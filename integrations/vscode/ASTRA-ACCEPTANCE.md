# Accettazione di BezzBrainOS 1.0.0

## Release locale del 1° gennaio 2027

| Ambiente | Risultato sulla 1.0.0 |
|---|---|
| Windows, Python 3.12.0 e 3.13.17 | 282 test superati e 3 riservati a POSIX per ciascun interprete |
| Ubuntu in WSL, Python 3.12.3 | 285 test superati. Avvio, riapertura dello stesso archivio e verifica degli script riusciti |
| Node su Windows | 99 test superati, inclusi versione, Setup e HTML della barra laterale |
| Benchmark | 5479, 5461, 7609 e 10096 caratteri sia su Windows sia su Linux |
| Dati sintetici | Scenari locali A02–A10 riusciti. Su una copia RC1 la cronologia resta intatta con integrità SQLite e chiavi esterne valide |
| Profilo VS Code isolato | Aggiornamento RC2 → 1.0.0 riuscito. L'host ha attivato il VSIX installato. Diff, annullamento, applicazione, Undo, rifiuto della proposta obsoleta, Planner, audit e storico CLI verificati. Scelte dei dialoghi simulate |
| Archivio ZIP | Avvio su una nuova cartella temporanea, riapertura, calcolo 3 × 57 = 171 tramite il bridge del VSIX installato, zero tentativi cloud |

Il VSIX contiene 20 file, inclusa la [guida italiana](INSTALLAZIONE.md). SHA-256 `F4678BC281C41D83D66628BDDA36A89135A3B0074F9C6E3937C1007B44C25347`.

VS Code ha segnalato una webview priva di CSP. L'HTML generato contiene la policy prima delle risorse e due script autorizzati con lo stesso nonce casuale, rinnovato al rendering successivo. Il test Node copre questa proprietà. L'applicazione della policy nel renderer e l'origine dell'avviso restano da confermare. Restano aperti macOS, CI remota e verifica manuale completa dei dialoghi. I risultati con OpenCode reale sono quelli delle candidate sotto. Nessuna nuova inferenza sulla build stabile.

## Storico della 1.0.0-rc.2

## Consolidamento del 1° gennaio 2027

| Ambiente | Verifica RC2 |
|---|---|
| Windows, Python 3.12.0 | 282 superati e 3 casi POSIX esclusi su 285 |
| Ubuntu in WSL, Python 3.12.3 | 285 superati, nessuna esclusione. Sintassi degli script, avvio e riapertura dello stesso store riusciti |
| Windows, Node 22.22.0 | 96 test superati |
| Benchmark del contesto | Quattro risultati identici su Windows e Linux, invariati rispetto alla RC1 |
| Aggiornamento SQLite | Sessione, memoria, documento e piano con quattro attività recuperati da uno store sintetico RC1. Controlli di integrità e chiavi esterne superati |
| VS Code 1.151.1 | Test nel profilo isolato superato. Installazione del nuovo VSIX riuscita sul profilo di prova che conteneva la RC1 |

Il primo collaudo Ubuntu ha rilevato che nella copia temporanea mancavano i metadati di prompt-toolkit. Dopo averli inclusi, l'intera suite è passata. Il test Linux ha usato una copia dei pacchetti Python già presenti, senza modificare Ubuntu. Non include Node o il provider su Linux.

Il test [desktop.cjs](test/desktop.cjs) verifica l'attivazione, la registrazione dei comandi, il diff nativo, l'annullamento, la modifica, Undo e il rifiuto della proposta precedente dopo Undo. Verifica anche il calcolo locale, il piano di studio, il report di audit e la lettura di storico e avanzamento dal terminale senza richieste al provider. Le scelte dei dialoghi sono simulate. Il test usa un profilo dedicato e dati sintetici.

Per ripeterlo da PowerShell nella cartella `integrations/vscode` con il core nel checkout e Python 3.12+ nel PATH, usare un profilo nuovo.

```powershell
$bezzTestProfile = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
code --user-data-dir "$bezzTestProfile/profile" --extensions-dir "$bezzTestProfile/extensions" --disable-extensions --skip-welcome --skip-release-notes --extensionDevelopmentPath="$PWD" --extensionTestsPath="$PWD/test/desktop.cjs" --new-window --wait
```

Il pacchetto `bezzbrainos-1.0.0-rc.2.vsix` contiene 19 file. SHA-256 `2DD455FA79C08F2AE8F0E2FEF975D5D28801170DC5BF5BDDB3418A2A871957D2`. Il core Python deve essere aggiornato separatamente alla stessa versione.

Nel nuovo caso P05 della RC2 il bridge ha bloccato `/search sample` senza consumare quota. Sulla domanda pubblica complessa OpenCode ha registrato un solo tentativo e un solo turno verificato. Il router ha scelto Luna con Terra e Sol disponibili. L'escalation effettiva resta coperta solo nelle simulazioni.

Restano aperti macOS, Python 3.13, la matrice CI remota e la prova manuale completa dei dialoghi. I risultati storici P01–P05 sotto riguardano la RC1.

## Risultati della RC1

Il 1° gennaio 2027 la candidata ha superato i controlli locali su Windows, la prova nell'Extension Development Host e i casi P01–P05 via bridge con OpenCode reale. La validazione multipiattaforma resta aperta. Vedi [handoff](ASTRA-HANDOFF.md) e [guida alle nuove funzioni](../../docs/SKILLS-AND-PLANNER.md).

| Verifica | Esito |
|---|---|
| Python 3.12.0 | 282 casi, 279 superati, 3 esclusi perché specifici di POSIX |
| Node 22.22.0 | 94 superati. Rieseguiti gli 11 del bridge dopo la correzione OpenCode |
| Contesto | 4 scenari invariati, 5479, 5461, 7609 e 10096 caratteri |
| VS Code 1.151.1 | Attivazione, comandi, vista, diff, modifica nativa, Undo, cronologia condivisa e report Planner e Audit |
| Distribuzione locale | VSIX creato con vsce, 19 file, installazione riuscita nel profilo temporaneo |
| OpenCode 2.6.7 | Luna su dati sintetici con limite Sol. 12 tentativi applicativi complessivi, inclusi il primo fallimento e due interruzioni volontarie |
| Git | Controllo degli spazi superato. Nessun file in staging, nessun commit, tag o push |

Il primo P01 ha registrato due passaggi e il controllo del trasporto ha respinto il risultato. P02–P05 hanno funzionato con l'impostazione originaria. Dopo aver ridotto il limite dell'agente da due passaggi a uno, una nuova domanda P01 ha superato la verifica su copia isolata. La stessa modifica è stata applicata al progetto con aggiornamento del digest. P02–P05 sono stati rieseguiti con successo sulla configurazione finale. I tentativi applicativi includono le verifiche di entrambe le configurazioni e non quantificano la quota dell'abbonamento.

Il collaudo ha usato dati temporanei e profili separati. Le prove desktop hanno combinato API native di VS Code e risposte simulate ai dialoghi. Le prove OpenCode hanno usato il bridge reale. Mancano il percorso manuale completo nella UI, una vera escalation a Terra o Sol e gli esiti della CI su Windows, macOS e Linux. La cancellazione remota del provider rimane indeterminata.

I test in `tests/test_unified_assistant.py` coprono il percorso importazione → esercizio locale → piano → avanzamento dal bridge → quiz revisionato → domanda pubblica isolata. Coprono anche il rollback dei piani, la ricorrenza, il confronto fra documenti, i limiti di budget, le etichette delle fonti e il punto di pareggio. I test Node usano anche un vero processo Python con store temporaneo.

## Riproduzione dei controlli automatici

Eseguire da PowerShell nella root BezzBrainOS, usando la `.venv` esistente:

```powershell
.\.venv\Scripts\python.exe -B -m unittest -q
.\.venv\Scripts\python.exe -B -m benchmarks.context
node --test integrations/vscode/test/*.test.js
git status --short
git diff --check
```

Baseline: Python 271 test, OK con 3 skip POSIX; Node 91/91; benchmark 4 scenari,
exit code 0. Non installare pacchetti o rigenerare il virtual environment per
replicare un risultato già ottenuto. Rilevare eventuali dipendenze mancanti.
Su Linux/macOS ripetere anche gli smoke test POSIX previsti dalla CI.

Se Git segnala ownership diversa nell'ambiente sandbox, la verifica locale è
stata eseguita con l'opzione limitata al singolo comando:

```powershell
git -c safe.directory=C:/Users/ribez/Documents/BezzBrainOS status --short
```

Non è stata modificata la configurazione Git globale.

## Scenari su dati sintetici e copertura effettiva

Usare una copia di sviluppo con store separato, non l'installazione personale.
Per la CLI specificare `--data` verso una directory temporanea nuova. Per il
desktop selezionare un checkout di prova separato con il suo `data/`; verificare
in `bridge.js` il percorso effettivamente usato prima di importare o cancellare.
Seguire la configurazione Extension Development Host già presente. Non avviare
CLI e IDE insieme sullo stesso store se non per il caso di esclusione reciproca.

Registrare per ogni caso: OS/versioni, azioni, risultato atteso, osservato,
esito e difetto riproducibile. Evitare contenuti personali nei resoconti.

| ID | Caso | Risultato atteso | Stato |
|---|---|---|---|
| A01 | CLI e IDE: `3*57?`, poi riaprire la stessa sessione | 171, nessuna inferenza; cronologia condivisa | OK nel Development Host tramite bridge e lettura CLI |
| A02 | Memoria: aggiungere, filtrare, modificare, rifiutare e poi confermare rimozione | Modifiche soltanto dopo conferma; catalogo coerente tra CLI e IDE | OK su CLI e bridge con conferme simulate |
| A03 | Dichiarazione sintetica IT/EN in chat IDE; Save/Edit/Ignore | Revisione locale; Ignore non salva, Save esplicito salva; nessuna inferenza | OK sui flussi automatici IT/EN. Dialoghi manuali aperti |
| A04 | Audit con duplicati, negazione esplicita, valore numerico diverso e record vecchio | Solo suggerimenti locali; nessuna risoluzione automatica | OK su report desktop e casi sintetici |
| A05 | Still current, poi edit e delete | Timestamp persistente; edit lo invalida, delete lo rimuove; consenso invariato | OK su CLI, bridge e SQLite |
| A06 | Import TXT/MD/DOCX/PDF testuali, ricerca e metadati | Import restricted; riferimenti leggibili e corretti; errori supportati spiegati | OK con fixture dei quattro formati, PDF incluso |
| A07 | Refresh documento precedentemente condivisibile | Stesso ID, contenuto nuovo, visibilità restricted; preview precedente inutilizzabile | OK su TXT, stesso ID, solo testo nuovo e visibilità ripristinata |
| A08 | Preview memoria/documenti, poi modifica fonte, cambio sessione o installazione | Preview invalidata o invio rifiutato; nessun invio di evidenza diversa da quella revisionata | OK per fonte obsoleta e cambio sessione. Cambio installazione simulato |
| A09 | Annullare review, conferma nativa o import | Nessuna mutazione/inferenza non autorizzata; UI utilizzabile | OK nelle simulazioni di annullamento |
| A10 | Lock CLI/IDE durante operazione concorrente sullo stesso store | Secondo accesso rifiutato chiaramente, nessuna corruzione | OK su processi indipendenti Windows |
| A11 | Cloud disabilitato, sessione privata e budget esaurito | Condivisione bloccata dal core; nessun nuovo tentativo provider | OK con provider simulato e contatori |
| A12 | Host diff: review, rifiuto Apply, Apply confermato, Undo, documento modificato prima di Apply | Solo modifica revisionata su versione valida; Undo nativo; proposta obsoleta rifiutata | OK diff, modifica e Undo reali. Conferme e versione obsoleta simulate |
| A13 | Rendering HTML/link ostili, Markdown e Copy; streaming provvisorio | Testo ostile inerte, copia esplicita; risposta definitiva distinta dalla preview | OK nei test DOM e streaming. Verifica visiva aperta |
| A14 | Workspace manuale/auto e diff staged su repository sintetico | Solo estratti revisionati; nessuna modifica Git, staging o comando scelto dal modello | OK con file e repository sintetici. Scelta tramite UI simulata |

I casi seguenti usano il provider reale e consumano quota. Il resoconto riporta gli esiti ottenuti con richieste sintetiche.

| ID | Caso | Risultato atteso | Stato |
|---|---|---|---|
| P01 | Spiegazione pubblica ordinaria via IDE | Risposta finale verificata; live preview se compatibile; ledger coerente | OK dopo correzione, 8 aggiornamenti e risposta finale verificata |
| P02 | Invio esplicito di estratti memoria/documento revisionati | Un tentativo Luna, fonti previste, turno escluso dal riuso automatico | OK quiz documentale con risposta corretta e [K1]. Memoria simulata |
| P03 | Dopo P02: `Continue.`, poi `What is ACID?`, poi `Give an example.` | Richiesta ambigua bloccata; domanda pubblica autonoma e seguito usano solo segmento pubblico | OK, blocco senza consumo e poi 0 e 1 turni inclusi |
| P04 | Stop durante una richiesta | Nessun turno completato falso, nessun retry automatico; annullamento remoto non dato per certo | OK locale, 1 tentativo e nessun turno aggiunto |
| P05 | Richiesta pubblica complessa con escalation autorizzata | Al massimo Luna + un worker; consenso/budget ricontrollati; nessuna escalation forzata dal test | OK, una sola chiamata a Luna. Nessun worker reale osservato |

## Stato dei controlli sulla candidata

- [ ] Revisione completa con rilievi classificati e riproducibili; blocchi su
  integrità dei dati, consenso o correttezza risolti o esplicitamente aperti.
- [x] Regressioni mirate per i difetti corretti; suite Python/Node e benchmark verdi.
- [x] Casi manuali registrati; casi non eseguiti indicati senza dichiararli passati.
- [x] Stato CI sugli OS supportati distinto dai risultati Windows locali.
- [x] Roadmap e architettura allineate alla discovery IDE già implementata.
- [x] Diff finale privo di dati, credenziali, database o log personali.
- [x] Nessun commit/push/tag/staging eseguito; elenco modifiche pronto per l'utente.
