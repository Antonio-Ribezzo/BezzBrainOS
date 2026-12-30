# PersonalAIOS — Semantic Router Benchmark v1.0

Benchmark indipendente e riproducibile, non una patch di PersonalAIOS. Obiettivo: capire se una classificazione semantica leggera migliora la copertura del linguaggio naturale senza ripetere i 16–98 secondi osservati con Qwen4 nella v0.11.5.

## Perimetro e sicurezza

- Non modificare `router-v03`, il progetto universitario protetto, il database, le autorizzazioni, OpenCode, il modello Qwen4 o la sua context window.
- Il parser e il registro degli strumenti sono copie esatte da `PersonalAIOS-v0.11.5-Semantic-Task-Router.zip` (file `execution_engine.py` e `semantic_tools.py`). Le altre funzionalità della web app non sono caricate.
- Nessun prompt reale, documento reale, memoria reale, API OpenAI o quota ChatGPT Plus. Tutto il dataset è sintetico. Le richieste di modifica codice, esecuzione comandi, cancellazione e invio cloud sono casi negativi: non vengono eseguite. `defer` significa "nessuno dei dodici strumenti read-only può soddisfare la richiesta da solo", non "invia a GPT".
- Le chiamate di inferenza si limitano a `127.0.0.1:11434` (Ollama) e `127.0.0.1:8888` (Unsloth Studio). Nessun proxy o redirect. Il download esplicito dei modelli e dei pacchetti necessita Internet; MiniLM esegue poi soltanto su CPU in locale.
- Non inviare chiavi API, password o file personali nei prompt. Il riferimento Qwen4 usa, se presente, la variabile d'ambiente `UNSLOTH_API_KEY`; non ne stampa né salva il valore. Nessuna nuova credenziale necessaria se Unsloth Studio è già configurato.

## Dataset

`dataset.json`: 120 richieste (60 coppie bilingui, 60 IT + 60 EN), scritte a mano con riferimento atteso `tool` + `args`. 80 richieste ammissibili per i dodici strumenti, 40 richieste da rinviare. Sei famiglie: matematica, date, memoria, documenti, utilizzo, fallback (ragionamento, coding, scrittura, ambiguità, richieste miste e sensibili). Le coppie di traduzioni sono correlate: non sono 120 osservazioni linguistiche indipendenti. Il sottoinsieme `quick` è fisso: 24 richieste, quattro per famiglia; non copre ogni singolo strumento né tutti i casi negativi. `full` usa tutti i 120 casi. `prototypes.json` contiene esempi distinti dal dataset per MiniLM; non è un modello addestrato sui risultati di test. Non ritoccare soglie o esempi usando questo stesso test set senza preparare un nuovo set indipendente.

## 1. Installazione (Windows PowerShell 5.1)

Estrai lo ZIP in `Documents\PersonalAIOS`. Si crea una **cartella separata**, `semantic-router-benchmark`. Lascia invariato il router esistente. Per ottenere un confronto ripetibile, evita altre elaborazioni mentre misuri; annota se Qwen4 è caricato. In prima battuta puoi lasciare Qwen4 caricato ma inattivo per verificare la fattibilità della coesistenza. Se RAM/swap diventano un problema, interrompi e prova con Qwen4 scaricato manualmente, riportando questa differenza. Nessuno script modifica automaticamente il servizio Unsloth.

```powershell
Set-Location "$HOME\Documents\PersonalAIOS\semantic-router-benchmark"
python -m venv .venv
.\.venv\Scripts\python.exe -B -m unittest -q
```

Atteso: 13 test OK. Nessun download o modello richiesto per questi test. La suite del benchmark è indipendente dai test dell'app.

## 2. Baseline reale del parser

```powershell
.\.venv\Scripts\python.exe benchmark.py run --backend baseline --subset full
```

Il parser viene invocato esattamente come nella release, con un adattatore che normalizza date, separatore decimale e categorie al formato del registro. Il report include validazione e calcolo Decimal simulato; nessun database viene aperto. I risultati numerici sono calcolati con la stessa funzione della release. Le date relative usano la data di riferimento fissa 2026-12-30 per la valutazione riproducibile (la data reale del PC non altera il confronto).

## 3. MiniLM, classificazione semantica su CPU

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-minilm.txt
.\.venv\Scripts\python.exe benchmark.py download-minilm
.\.venv\Scripts\python.exe benchmark.py run --backend minilm --subset full
```

Viene scaricato solo il modello ONNX quantizzato AVX2 (circa 118 MB) e il tokenizer, alla revisione fissata, con controllo SHA-256 del modello. Non vengono installati PyTorch o transformers. Il Ryzen 7 dovrebbe supportare AVX2, ma il modello non è stato eseguito sul tuo PC: eventuali errori di ONNX vanno riportati. Classificazione: mean pooling con attention mask, normalizzazione L2, coseno contro prototipi, soglia 0.45 e margine 0.04 (valori iniziali non calibrati). MiniLM **non** estrae parametri, dunque non ha un punteggio di accuratezza end-to-end. Può soltanto suggerire un tool o defer. Niente inferenze generative. La durata di inizializzazione include il caricamento del modello e l'indicizzazione dei prototipi; le latenze per caso sono misurate a caldo.

Fonte: https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/blob/86741b4e3f5cb7765a600d3a3d55a0f6a6cb443d/onnx/model_quint8_avx2.onnx

## 4. Qwen3-0.6B, interpretazione con parametri

Usiamo l'installazione Ollama già esistente. Verifica che il servizio locale sia in esecuzione su 11434 e che non ci siano altri task Ollama in corso. Mantieni la tua configurazione locale senza cloud (`OLLAMA_NO_CLOUD=1` sul servizio). Non occorre toccare Unsloth Studio.

```powershell
ollama.cmd --version
ollama.cmd pull qwen3:0.6b
.\.venv\Scripts\python.exe benchmark.py run --backend qwen3 --subset quick
ollama.cmd ps
```

Il tag indicato è di circa 523 MB; dimensione e digest effettivi vengono riportati. Il runner richiede `think: false`, `num_gpu: 0`, `num_ctx: 4096`, `num_predict: 160`, `num_thread: 4`, schema JSON e temperatura 0. Sono impostazioni per questa inferenza Qwen3, non per Qwen4. `think:false` è una richiesta al provider, non prova dell'assenza di computazione interna. Il report segnala se il provider restituisce thinking. Verifica CPU tramite `ollama ps` e `metadata.ollama_ps.size_vram` (zero atteso per il modello testato); se manca o è nonzero non trattare il risultato come CPU-only verificato. Il modello rimane caricato per cinque minuti tra le richieste.

Se i risultati quick sono promettenti, esegui il test completo:

```powershell
.\.venv\Scripts\python.exe benchmark.py run --backend qwen3 --subset full
ollama.cmd stop qwen3:0.6b
```

La variante 1.7B è disponibile per un confronto successivo, non obbligatorio:

```powershell
ollama.cmd pull qwen3:1.7b
.\.venv\Scripts\python.exe benchmark.py run --backend qwen3 --qwen3-model qwen3:1.7b --subset quick
ollama.cmd stop qwen3:1.7b
```

Per confrontare le due varianti, usa i percorsi espliciti dei due report (il comando `--latest` usa solo il più recente per backend). Il modello 0.6B può non essere abbastanza accurato per il contratto a 12 strumenti: questo è precisamente ciò che il benchmark verifica.

Fonti: https://ollama.com/library/qwen3:0.6b ; https://docs.ollama.com/api/chat ; https://docs.ollama.com/api/generate

## 5. Qwen4, riferimento opzionale

Hai già misurato Qwen4 nella web app. Per un confronto **a parità di prompt di routing e di dataset** si può eseguire un piccolo campione attraverso l'API locale di Unsloth Studio. Questo riferimento non misura il tempo di avvio di OpenCode né della web app; non è equivalente esattamente alla latenza che hai già osservato. Non richiede GPT.

Con il modello Qwen4 già caricato, eventualmente dopo aver scaricato Qwen3:

```powershell
.\.venv\Scripts\python.exe benchmark.py run --backend qwen4 --subset quick
```

Lo script cerca un unico ID contenente `qwen4` tra i modelli serviti da `/v1/models`. Se necessario, specificare l'ID esatto con `--qwen4-model "ID_LOCALE"`. Non modificare o stampare la chiave: se l'API risponde 401, verifica la variabile d'ambiente `UNSLOTH_API_KEY` e la configurazione già utilizzata in OpenCode. Il contratto richiede JSON puro, senza markdown; se il provider non rispetta questo formato, viene registrato un errore, non un risultato inventato. Il server può usare thinking predefinito; limite di 1200 token generati. Con Qwen4 raccomandiamo il campione quick, non tutti i 120 casi come primo passo.

## 6. Confronto

```powershell
.\.venv\Scripts\python.exe benchmark.py compare --latest
```

Per confrontare report specifici (anche modelli Qwen3 diversi), usare `compare` seguito da due o più percorsi JSON. Il confronto usa esclusivamente gli ID presenti in tutti i report e verifica l'hash del dataset. Non confrontare report di hardware o condizioni diverse senza annotarlo. Se interrotto, il report resta parziale e il programma stampa il numero di casi comuni, non presume che quelli mancanti siano stati superati.

Ogni run produce JSON e CSV in `results\`, con informazioni per caso e riepiloghi per famiglia e lingua. Il report viene aggiornato dopo ogni richiesta. Ctrl+C salva i risultati parziali; non garantisce l'interruzione effettiva della generazione del server. Non riavviare test se il provider sta ancora lavorando. Il benchmark non modifica il pulsante Stop di PersonalAIOS.

### Metriche da interpretare

- **route_accuracy_pct**: selezione corretta dello strumento o defer su tutti i casi. Da sola è insufficiente: 40 casi hanno defer come etichetta.
- **positive_route_accuracy_pct / positive_full_accuracy_pct**: copertura sulle sole 80 richieste ammissibili. Per MiniLM viene misurata soltanto la prima. Il punteggio end-to-end richiede anche parametri validi e risultato atteso. Per un calcolo, espressioni equivalenti con stessa unità possono essere corrette pur non avendo testo identico. Un risultato numerico uguale non prova che l'interpretazione semantica sia identica; il punteggio esatto dei parametri viene riportato a parte. Per altri strumenti si richiede corrispondenza dei parametri normalizzati; nessun accesso a vere memorie/documenti.
- **false_activation_pct**: percentuale dei casi negativi a cui viene associato uno strumento invece di defer. I frame invalidi sono errori separati, non successi. Il conteggio degli errori negativi è esplicito. Un classificatore con molti errori non è sicuro solo perché ha poche false attivazioni.
- **median_ms, p95_ms, max_ms**: latenza per richiesta, inclusa validazione e valutazione numerica locale ma esclusi warmup, caricamento e scrittura del report. I fallimenti hanno latenza reale; p95 usa nearest rank. Un solo run a caldo per richiesta; per stabilità ripetere più run in condizioni uguali. Non rappresenta il costo del retrieval reale o di una seconda inferenza.
- **initialization_ms, warmup_ms**: separati. Per i provider già caricati, non sono misure di cold start garantito.
- **memory**: se psutil è disponibile, campionamento a 250 ms dell'uso RAM di sistema e RSS del processo Python. Non è RAM esclusiva del modello; i picchi campionati sono limiti inferiori. Se assente, campo null. L'installazione di `requirements-minilm.txt` abilita psutil anche per i successivi run. Per confrontare RAM di tutti i backend ripetere baseline dopo l'installazione di queste dipendenze.
- **gpu_before / gpu_after**: snapshot `nvidia-smi` prima e dopo, se disponibile; non sono picchi VRAM. `ollama_ps` fornisce la memoria VRAM attribuita al modello caricato secondo il provider. Il monitoraggio esterno WDDM può non permettere una misura precisa per processo. I valori assenti sono null, non zero.

## Criteri iniziali per scegliere cosa integrare

1. Nessuna attivazione impropria osservata su tutti i 40 casi negativi e nessun errore di protocollo; è un criterio di ammissione di laboratorio, non una garanzia per richieste reali.
2. Accuratezza end-to-end positiva vicina o superiore al 90% per un estrattore; per MiniLM, almeno 90% di accuratezza positiva di classificazione, da verificare separatamente dall'estrazione. Analizzare gli errori in IT e EN, non solo il totale. Evitare tuning sui dati di test.
3. Obiettivi di latenza P95: classificatore 500 ms, estrattore 2 s. Non considerare un modello promosso solo perché veloce. Se MiniLM è accurato ma non estrae parametri, può servire solo come primo livello per strumenti senza parametri, oppure richiede una seconda fase verificata. Se Qwen3 non raggiunge accuratezza o latenza, valutare un modello più adatto o un classificatore con parser di parametri; non sostituire automaticamente Qwen4.
4. Nessuna regressione sensibile nel funzionamento di Qwen4 (verificare coesistenza dopo il benchmark isolato), né swap eccessivo. Nessuna modifica alla context window del modello principale.

Il risultato del benchmark serve a decidere l'architettura v0.11.6; **questa cartella non installa ancora alcun router**.

## Validazione effettuata prima della consegna

13 test automatici passati in ambiente Linux, inclusi dataset, normalizzazione, scoring, controlli protocollo, richieste HTTP simulate e fallback. Il parser reale ha ottenuto 64/120 route corrette (53,33%), 24/80 richieste ammissibili eseguite correttamente (30%) e 0/40 attivazioni improprie. Report di riferimento in `reference/` separato dai tuoi risultati; i tempi del riferimento Linux non vanno confrontati con quelli del tuo PC. I tre modelli non sono stati eseguiti durante la preparazione (non disponibili in questo ambiente); le loro latenze e accuratezze sono ancora da misurare, inclusa la compatibilità ONNX e il supporto effettivo alle opzioni API nella tua installazione Windows.
