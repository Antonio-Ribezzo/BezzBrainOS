# Installare BezzBrainOS 1.0.0 in VS Code

Per usare BezzBrainOS nel profilo quotidiano servono **VS Code desktop 1.90 o successivo**, **Python 3.12 o successivo con SQLite e FTS5** e due componenti della stessa versione. Il core Python gestisce i dati. Il file `bezzbrainos-1.0.0.vsix` aggiunge la barra laterale all'editor. Puoi usarli in locale senza account cloud. Per installare il VSIX già pronto puoi fare a meno di Node.js, npm e F5.

| Situazione | Da dove iniziare |
|---|---|
| Hai già BezzBrainOS con le tue conversazioni | Segui **1A**, poi **2** e **3**. Salta 1B. |
| Parti da zero con `BezzBrainOS-1.0.0.zip` | Estrai lo ZIP e segui **1B**, **2** e **3**. |
| Hai solo il VSIX | Procurati anche il core 1.0.0. Il VSIX da solo non contiene Python, dati o modelli. |

## 1A. Conservare l'installazione esistente su Windows

1. Esci dal terminale BezzBrainOS con `/exit` e chiudi le finestre che usano il core. A programma fermo fai una copia privata dell'intera cartella `data`, inclusi gli eventuali file ausiliari di SQLite. Conservala fuori dal progetto insieme alla versione precedente. I dati locali sono in chiaro.
2. In PowerShell vai nella **radice** dell'installazione. Se hai scelto un altro percorso, adattalo.

```powershell
Set-Location "$env:USERPROFILE\Documents\BezzBrainOS"
Get-Content .\VERSION
Test-Path .\data\conversations.sqlite3
```

3. Se leggi `1.0.0` e `True`, esegui `.\bezz.cmd --status`. Verifica la versione e la sessione. Questo controllo non invia richieste al modello. Se il database manca, cerca la radice corretta prima di continuare. **Non eseguire `--init` o `--migrate` su un'installazione esistente.**
4. Se la versione è precedente, estrai lo ZIP in una cartella separata. Prepara lì solo l'ambiente Python come in 1B. A programmi chiusi copia la cartella `data` nella nuova radice, che deve essere ancora priva di dati. Esegui `.\bezz.cmd --status` dalla nuova radice. Conserva l'originale. Evita di sovrascrivere un checkout con modifiche locali.

La barra laterale usa `data` nella radice scelta. Un archivio avviato dal terminale con `--data` su un altro percorso resta separato. Non unire a mano due database.

## 1B. Prima installazione su Windows

Estrai tutto `BezzBrainOS-1.0.0.zip`, per esempio dentro `Documenti`. Mantieni la cartella in una posizione stabile, privata e scrivibile. Apri PowerShell e prepara Python nella cartella che contiene `VERSION`.

```powershell
Set-Location "$env:USERPROFILE\Documents\BezzBrainOS-1.0.0"
Get-Content .\VERSION
if (-not (Test-Path .venv)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r requirements-terminal.txt -r requirements-documents.txt
```

Se hai Python 3.13 usa `py -3.13`. In assenza del launcher `py`, controlla `python --version` e usa `python -m venv .venv` con un interprete compatibile. Le dipendenze installate da pip aggiungono l'interfaccia avanzata del terminale e la lettura PDF. Il core di base funziona anche senza questi pacchetti.

**Solo per un archivio nuovo**, crea i dati una volta e controlla lo stato.

```powershell
.\bezz.cmd --init
.\bezz.cmd --status
```

Prima di procedere controlla che esistano `VERSION`, `bezzbrainos\ide_bridge.py`, `cloud-workspace` e `data\conversations.sqlite3` nella stessa radice.

## 2. Installare il VSIX nel profilo che usi

Apri VS Code desktop nel profilo desiderato e chiudi eventuali finestre *Extension Development Host*. Scegli uno dei due metodi.

- **Interfaccia grafica**. Premi `Ctrl+Shift+X`, apri il menu `…` del pannello Estensioni e scegli **Install from VSIX…** (*Installa da VSIX…*). Seleziona `integrations\vscode\bezzbrainos-1.0.0.vsix` dentro la radice. Verifica la provenienza del pacchetto prima di accettare gli avvisi.
- **PowerShell**. Dalla radice usa i comandi seguenti se `code` è nel PATH. Per un profilo personalizzato puoi scegliere il metodo grafico direttamente in quel profilo.

```powershell
code --install-extension .\integrations\vscode\bezzbrainos-1.0.0.vsix
code --list-extensions --show-versions | Select-String 'bezzbrainos-local.bezzbrainos@1.0.0'
```

Controlla che l'estensione abilitata sia **BezzBrainOS 1.0.0** (`bezzbrainos-local.bezzbrainos`). Ricarica la finestra quando richiesto oppure usa `Ctrl+Shift+P` e **Developer: Reload Window**. Il pacchetto è locale. Per gli aggiornamenti installa manualmente il VSIX corrispondente al nuovo core. Vedi le istruzioni Microsoft per [installazione da VSIX](https://code.visualstudio.com/docs/configure/extensions/extension-marketplace#_install-from-a-vsix) e [riga di comando](https://code.visualstudio.com/docs/configure/command-line).

## 3. Collegare il core e verificare il funzionamento

1. Apri una cartella di lavoro **locale e attendibile**. Per la prima prova basta una cartella vuota. Usa la finestra desktop locale, fuori da SSH, WSL remoto, container e browser.
2. Premi l'icona del cervello nella barra delle attività, poi **Setup**. In alternativa usa `Ctrl+Shift+P` e **BezzBrainOS: Select trusted core installation**.
3. Seleziona la radice preparata al punto 1, per esempio `C:\Users\<utente>\Documents\BezzBrainOS`. Evita di selezionare `integrations\vscode`, `data`, `.venv` o il progetto su cui stai lavorando. Leggi il percorso nel dialogo e scegli **Trust installation** solo se conosci il codice. VS Code eseguirà Python da quella posizione.
4. Scegli **New**, lascia il cloud disattivato, scrivi `3*57?` e premi **Send**. Deve comparire **= 171** senza consumare quota. Ricarica la finestra e riapri la conversazione per verificare la persistenza.
5. Con **Planner** puoi consultare l'agenda. **Memory** e **Knowledge** gestiscono memoria e documenti. Usa i comandi con `/` nel terminale. Prima di tornare alla barra laterale chiudi l'eventuale sessione interattiva del terminale con `/exit`.

## Cloud facoltativo

Installa la CLI nativa OpenCode compatibile e configura l'accesso direttamente in OpenCode. Consulta `docs/INSTALLATION.md` per la rilevazione del binario. Riavvia completamente VS Code se hai cambiato il PATH. `--status` indica la disponibilità locale, senza verificare autenticazione o credito.

In una nuova conversazione scegli `luna` come livello massimo e **Enable cloud**. Conferma solo se accetti l'invio e il consumo di quota. Prova con una domanda pubblica e usa **Disable cloud** per revocare il consenso. Prima di condividere codice, note o documenti controlla ogni anteprima. Evita credenziali e materiale riservato. Una risposta locale corretta non verifica il provider.

## Problemi frequenti

| Sintomo | Intervento |
|---|---|
| `code` non riconosciuto | Installa il VSIX dal menu Estensioni. |
| Icona assente | Controlla profilo, versione installata, stato di abilitazione e attendibilità della cartella. Cerca il comando di Setup e ricarica la finestra. |
| `versions differ` o `Cannot read VERSION` | Controlla la radice, la versione mostrata nelle Estensioni e `Get-Content .\VERSION`. Installa la coppia corrispondente e ripeti Setup. |
| `Missing default data store` | Verifica il percorso del database. Se avevi già conversazioni, ripristina la radice corretta o il backup. |
| Python non parte | Controlla `.\.venv\Scripts\python.exe --version`. L'estensione cerca prima `.venv` nella radice e poi `python` nel PATH di Windows. |
| Archivio occupato | Chiudi il terminale BezzBrainOS o attendi la fine dell'operazione in un'altra finestra. Premi **Refresh**. Evita di cancellare file di lock. |
| OpenCode assente | Verifica la CLI nativa dal terminale e riavvia VS Code. Puoi continuare a usare le operazioni locali. |

## Disinstallazione e ripristino

In Estensioni cerca **BezzBrainOS**, scegli **Disinstalla** e ricarica la finestra. La cartella del core e i dati rimangono sul disco. Per tornare alla versione precedente conserva separatamente anche i dati nuovi, reinstalla il vecchio VSIX e seleziona in Setup la vecchia radice con il backup corrispondente. Non aprire un database aggiornato con codice precedente senza aver verificato la compatibilità.

## Linux e macOS

Dalla radice estratta esegui `sh setup.sh` con Python 3.12+ e supporto `venv`. Esegui `./bezz --init` solo per un archivio nuovo, poi `./bezz --status`. Installa con `code --install-extension ./integrations/vscode/bezzbrainos-1.0.0.vsix` o usa il menu grafico. Segui il punto 3. Su macOS usa `Cmd+Shift+P` per la tavolozza. La verifica desktop di questa release riguarda Windows. Per la copertura dettagliata vedi `docs/releases/v1.0.0.md`.
