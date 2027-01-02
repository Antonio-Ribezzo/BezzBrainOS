# Primo desktop Linux di BezzBrainOS

Il prototipo apre **Memoria**, **Agenda** e **Documenti**. Memoria permette di cercare, aggiungere, modificare ed eliminare voci. Agenda mostra gli impegni salvati dal terminale. Documenti importa appunti e cerca passaggi nell'archivio. I temi chiaro e scuro sono salvati per l'utente Linux. Tutte le operazioni funzionano offline.

## Avviare la VM

Per provare direttamente il desktop usa [BezzBrainOS Live](LIVE.md). Le istruzioni qui sotto servono per lavorare su una VM Debian installata con un archivio persistente.

## Preparare la VM Debian

Usa una nuova VM con disco virtuale e [Debian 13 amd64](https://www.debian.org/releases/stable/) minimale. Per iniziare prova con 2 CPU virtuali, 2 GiB di RAM e 12 GiB di disco dinamico. Sono parametri di laboratorio. Nell'installer scegli un utente ordinario e il sistema di base, deselezionando gli ambienti desktop. Avrai bisogno della rete per installare i pacchetti e trasferire il codice.

Nella VM installa i pacchetti con l'account amministrativo.

```sh
sudo apt update
sudo apt install --no-install-recommends python3 python3-gi gir1.2-gtk-3.0 gir1.2-vte-2.91 xserver-xorg xinit xauth openbox fonts-dejavu-core
```

Copia nella VM la radice del progetto con `bezzbrainos/`, `bezz`, `cloud-workspace/` e `integrations/linux/`. Per la prova usa una copia senza `data/`, `.venv/` o credenziali. Accedi alla console della VM come utente ordinario. Dalla radice del progetto lancia la sessione e poi disconnetti la rete virtuale per la prova offline.

```sh
startx /bin/sh "$PWD/integrations/linux/session.sh"
```

Chiudendo Bezz torni alla console. Per aprire il prototipo in una sessione grafica già avviata usa `python3 -B integrations/linux/desktop.py`. Dipendenze della VM documentate da [Debian](https://packages.debian.org/stable/python3-tk).

## Provare con due utenti

1. Apri **Memoria**, crea una voce con un valore di prova, aprila dalla lista e correggila. Passa al tema scuro, chiudi e riapri la sessione. Devi ritrovare la voce aggiornata e il tema scuro.
2. Torna alla console. Prova `/memory` e poi `/planner task - today Rileggere la bozza` nel terminale. Conferma con `YES` ed esci con `/exit`. Riapri il desktop e controlla la voce in **Agenda**.
3. In **Documenti** importa un file TXT di prova, per esempio contenente «Consegna della bozza entro venerdì», e cerca `bozza`.
4. Accedi nella VM con un secondo utente Linux e apri il desktop da una copia accessibile a quell'utente. Memoria e agenda devono partire vuote e il tema predefinito è chiaro.

Desktop e terminale lavorano sullo stesso archivio se passi il percorso esplicitamente al terminale. Chiudi il terminale prima di tornare al desktop.

```sh
./bezz --data "${XDG_DATA_HOME:-$HOME/.local/share}/bezzbrainos/data"
```

Il desktop crea questo archivio al primo avvio. `--data /percorso/archivio` permette di selezionarne un altro. Le impostazioni del tema sono in `${XDG_CONFIG_HOME:-$HOME/.config}/bezzbrainos/theme`.

Annota configurazione della VM, tempo di avvio, RAM a riposo e spazio usato. Questa procedura avvia il desktop dalla console di una VM Debian già installata.
