# BezzBrainOS · Passaggio a ChatGPT

## Incarico per questa chat

Progettiamo la **persistenza facoltativa della VM Linux** di BezzBrainOS. Parti dal comportamento della build live attuale e proponi una modifica piccola e verificabile. L'obiettivo è ritrovare memorie, attività, documenti importati e tema dopo lo spegnimento, quando l'utente ha scelto di usare un disco virtuale dedicato. L'avvio live temporaneo deve restare disponibile.

Se puoi leggere il repository, verifica i file indicati sotto prima di proporre la patch. Se hai soltanto questo documento, puoi preparare il progetto tecnico e indicare quali file ti servono per scrivere la patch. Tieni distinti il codice proposto e ciò che è stato davvero eseguito nella VM.

## Dove siamo arrivati

- Il core 1.0.0 è in Python e usa SQLite. Lo stesso core serve il terminale, l'estensione VS Code e il desktop Linux.
- La VM di prova usa Debian 13 amd64, LightDM e Openbox. Si avvia da un'ISO live e apre direttamente il desktop Bezz a tutto schermo. Una barra laterale porta a Memoria, Agenda, Documenti e al terminale VTE integrato. Ci sono due temi. Il layout iniziale è italiano e si può passare al layout USA dalla barra.
- Nella build più recente abbiamo verificato in VirtualBox l'avvio BIOS, i caratteri accentati e AltGr, il cambio di tastiera e la lettura dal desktop di una memoria salvata con `bezz` nel terminale. La build contiene una voce UEFI. L'avvio UEFI era stato provato sulla build precedente.
- La VM di collaudo ha 2 CPU virtuali, 2 GiB di RAM e nessuna rete. I dati della ISO live attuale sono temporanei. L'ISO generata resta locale. Il repository contiene il builder e le istruzioni per ricostruirla.

## File da leggere

Repository [Antonio-Ribezzo/BezzBrainOS](https://github.com/Antonio-Ribezzo/BezzBrainOS). Usa la revisione indicata nella chat o chiedi i file elencati.

| File nel repository | Cosa contiene |
|---|---|
| `integrations/linux/build-live.sh` | Assemblaggio Debian, configurazione del guest e voce GRUB |
| `integrations/linux/live-session.sh` e `desktop.py` | Avvio della sessione e interfaccia a tutto schermo |
| `integrations/linux/local.py` e `terminal.bashrc` | Percorsi dei dati e collegamento del terminale allo stesso archivio |
| `bezzbrainos/storage/migration.py` | Lock condiviso per le operazioni sull'archivio |
| `integrations/linux/LIVE.md` e `docs/ROADMAP.md` | Collaudo VM, ricostruzione dell'ISO e direzione del progetto |

Il desktop legge e scrive i dati in `$XDG_DATA_HOME/bezzbrainos/data`, con default `~/.local/share/bezzbrainos/data`, e salva il tema in `$XDG_CONFIG_HOME/bezzbrainos/theme`, con default `~/.config/bezzbrainos/theme`. Il terminale integrato richiama il core con `--data` sullo stesso percorso. Il lock del core risiede nel genitore della directory dati. Memorie e attività condividono `conversations.sqlite3`. La libreria usa `knowledge.sqlite3`.

## Criteri per questa tappa

1. **Avvio temporaneo.** La stessa ISO funziona senza disco virtuale e riparte vuota dopo un riavvio.
2. **Avvio con persistenza.** L'utente sceglie esplicitamente la modalità e prepara un disco virtuale dedicato. La proposta deve spiegare quale percorso viene conservato, come viene riconosciuto il volume e come viene segnalata la sua assenza. Valuta il supporto nativo di Debian Live e verifica le opzioni nella documentazione della versione in uso.
3. **Prova in VM.** Salva una preferenza sintetica, correggila, aggiungi un'attività, importa un TXT e passa al tema scuro. Spegni la VM e riavviala con lo stesso volume. Verifica gli ultimi valori da desktop e terminale. Ripeti senza il volume e controlla che l'avvio live resti utilizzabile. Un volume diverso deve partire con i propri dati.
4. **Risultato da consegnare.** Una decisione tecnica motivata, una patch o un elenco di modifiche per file e una procedura ripetibile in VirtualBox. Usa un disco nuovo e dati di prova per qualunque formattazione.

La memoria rimane dell'utente. I provider cloud, i modelli locali e la sincronizzazione con il telefono sono tappe separate. Le scelte di un utente, come abbonamento, lingua o ambito d'uso, sono esempi e restano configurabili. Mantieni la stessa interfaccia minimale e la possibilità di lavorare offline.
