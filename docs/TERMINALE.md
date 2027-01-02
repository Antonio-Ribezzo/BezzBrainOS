# BezzBrainOS da terminale

Alle 8:30 vuoi decidere cosa consegnare oggi. A metà mattina devi controllare i numeri di un preventivo e la sera vuoi ripassare lo stesso argomento per un esame. Questa guida segue le tre attività con dati di esempio. Puoi svolgerle tutte in locale.

## Avviare Bezz da PowerShell

Apri PowerShell e digita questi comandi, uno alla volta.

```powershell
bezz --status
bezz
```

Il primo mostra la versione, la sessione attiva e lo stato di Python e SQLite. Il secondo apre la conversazione. Quando compare `You >`, puoi scrivere `/help` per vedere i comandi o `3*57?` per provare un calcolo. Il risultato atteso è `= 171`. I comandi che iniziano con `/` negli esempi seguenti vanno inseriti qui, uno per volta.

**Se PowerShell dice che «bezz» non è riconosciuto**, dopo l'aggiunta del launcher al PATH chiudi e riapri l'applicazione che ospita il terminale. Se usi il terminale integrato, riavvia VS Code. Puoi controllare quale file viene eseguito con `Get-Command bezz`. Su Windows deve indicare `bezz.cmd` della tua installazione.

Puoi avviarlo subito anche nella finestra già aperta usando il percorso completo. Adatta il percorso se hai installato il progetto altrove.

```powershell
& "$env:USERPROFILE\Documents\BezzBrainOS\bezz.cmd"
```

Se sei già nella radice del progetto basta `.\bezz.cmd`. Se l'interfaccia si disegna male, usa `bezz --plain`. Se l'archivio è occupato, esci dall'altra sessione con `/exit` e riprova. Su macOS o Linux, dalla radice preparata con il setup, usa `./bezz --status` e `./bezz`. L'inizializzazione con `--init` serve solo alla prima creazione di un archivio vuoto. [Installazione](INSTALLATION.md)

## 08:30 · Pianificare due impegni

Apri una conversazione per la giornata e consulta gli impegni già presi.

```text
/new Giornata di lavoro e studio
/planner today
```

Aggiungi il preventivo come attività indipendente. Poi crea il piano di ripasso, che comprende un obiettivo e quattro attività distribuite su una settimana.

```text
/planner task - today Preparare il preventivo
/planner plan study today Ripassare i costi per l'esame
/planner agenda 7
```

Dopo ciascun comando che modifica il piano, leggi l'anteprima e digita `YES` al prompt di conferma. Nell'agenda vedrai le scadenze e un ID per ogni voce. Il trattino dopo `task` indica un'attività indipendente. `today` usa la data odierna del computer. Il Planner è condiviso tra le conversazioni.

## 10:00 · Verificare un preventivo

Prevedi 1.000 € di costi fissi, un prezzo di 25 € a pezzo e 15 € di costo variabile per pezzo. Il cliente chiede 120 pezzi. Inserisci i numeri nell'ordine indicato, senza simbolo di valuta o separatore delle migliaia.

```text
/economics 1000 25 15 120
```

Il margine è 10 € a pezzo. A 100 pezzi copri i costi. A 120 pezzi i ricavi sono 3.000 €, i costi totali 2.800 € e il risultato operativo 200 €. Quando hai davvero finito il preventivo, usa `/planner tasks` per ritrovare la riga **Preparare il preventivo**. Sostituisci `ID_PREVENTIVO` con l'ID di quella riga e conferma.

```text
/planner done ID_PREVENTIVO
```

## 18:00 · Ripassare dagli appunti

Salva un file di testo chiamato `costi.txt` in una cartella a tua scelta. Per provare l'esercizio puoi partire da queste due frasi.

> I costi fissi restano invariati al variare delle quantità prodotte entro un dato intervallo. Il margine di contribuzione unitario si ottiene sottraendo il costo variabile unitario dal prezzo di vendita.

In Bezz inserisci il percorso reale del file tra virgolette e conferma l'importazione con `YES`.

```text
/document-import "C:\Appunti\costi.txt"
/documents
```

Copia l'ID completo del documento appena importato e usalo al posto di `ID_APPUNTI`. Con il primo comando ritrovi il passaggio originale. Con il secondo ottieni una frase da completare e, più sotto, la soluzione con il riferimento al passaggio. Prova a rispondere prima di leggere la sezione **Answer key**.

```text
/sources --document ID_APPUNTI margine
/drill --document ID_APPUNTI margine
```

L'esercizio usa le parole presenti nel testo. Se cambi gli appunti, scegli anche una parola che compaia nelle tue frasi. Il documento appena importato può restare con visibilità `restricted` per tutto il ripasso.

## 18:30 · Chiudere la giornata

```text
/planner goals
/planner tasks all
/planner agenda 1
/exit
```

La prima vista mostra l'avanzamento del piano di studio. La seconda include il preventivo spuntato. L'ultima mostra le attività ancora aperte fino a domani, comprese quelle scadute. Il giorno dopo, avvia `bezz` e digita `/planner today` per ripartire dagli impegni salvati. Per consultare gli ultimi scambi della conversazione usa `/history`.

## Una domanda libera al modello

Se hai configurato OpenCode e vuoi una spiegazione aggiuntiva, digita `/cloud luna` nella conversazione, leggi la richiesta e conferma con `YES`. Puoi chiedere, per esempio, «Spiegami con un esempio inventato come distinguere costi fissi e variabili». La richiesta può consumare quota. Digita `/local` per revocare il consenso della sessione. Per esercitarti sugli appunti con `/drill` basta la modalità locale.

[Riferimento completo dei comandi](COMMAND-REFERENCE.md) · [Planner e strumenti di studio](SKILLS-AND-PLANNER.md)
