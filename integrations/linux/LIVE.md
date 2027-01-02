# BezzBrainOS Live in VirtualBox

L'ISO avvia una sessione su Debian 13 per PC a 64 bit. Dopo il menu di avvio compare il desktop di BezzBrainOS a tutto schermo. Nella barra laterale trovi **Memoria**, **Agenda**, **Documenti** e **Terminale**. Puoi usarli offline. L'account live `bezz` ha i permessi di un utente ordinario.

I dati live sono temporanei. Al riavvio memorie, attività, documenti importati e preferenze tornano allo stato iniziale. Usa dati di esempio.

## Avviare l'immagine

1. Crea una VM Debian a 64 bit con **2 CPU virtuali e 2 GiB di RAM** e salta la creazione del disco. Sono i parametri del laboratorio.
2. Assegna `dist/BezzBrainOS-live-amd64.iso` al lettore ottico e usa il controller grafico **VMSVGA**. Per la prova offline disabilita la scheda di rete e salta l'installazione automatica.
3. Avvia la VM e lascia selezionata **BezzBrainOS Live**. La sessione compare direttamente in **Memoria**.

Il filesystem live è in sola lettura con un livello scrivibile temporaneo. [Documentazione Debian Live](https://manpages.debian.org/trixie/live-boot-doc/live-boot.7.en.html)

## Tastiera e terminale

Il layout iniziale è **italiano**, con caratteri UTF-8. Il selettore nella barra laterale permette di passare al layout USA e tornare a quello italiano durante la sessione. In VirtualBox attiva la cattura della tastiera se le combinazioni vengono intercettate da Windows.

- **Ctrl+Alt+T** apre **Terminale** nella stessa schermata. Digita `bezz`, poi `/memory` o `/planner today`. Esci dal prompt Bezz con `/exit` prima di tornare a una vista che legge i dati.
- **Alt+1**, **Alt+2**, **Alt+3** e **Alt+4** aprono le quattro viste nell'ordine della barra. Il terminale resta attivo quando passi a un'altra vista.
- **Ctrl+Maiusc+C** e **Ctrl+Maiusc+V** copiano e incollano nel terminale. **Ctrl+C** resta disponibile per interrompere il comando in esecuzione.

Per controllare il layout, premi il tasto **è** e poi **AltGr+è** nel terminale. Devono comparire `è` e `[`. Prova anche `ò`, `à`, `ù`, `ì` e `@`. Il terminale integrato usa VTE. [VTE in Debian](https://packages.debian.org/trixie/gir1.2-vte-2.91)

## Ricostruire

Usa un ambiente Linux amd64 dedicato, con rete, qualche GiB libero in `/var/tmp` e i pacchetti `debootstrap` e `debian-archive-keyring`. Parti dalla radice del checkout. Fornisci un percorso di output che ancora non esiste.

```sh
sudo bash integrations/linux/build-live.sh "$PWD" "$PWD/BezzBrainOS-live-amd64.iso"
```

Il builder verifica la provenienza della base Debian tramite il portachiavi Debian, configura il guest in una directory temporanea e usa GRUB per generare il supporto BIOS ed EFI. Stampa il percorso di lavoro, il catalogo di avvio e la somma SHA-256. I repository Debian possono aggiornare i pacchetti tra una build e l'altra. [Manuale di grub-mkrescue](https://manpages.debian.org/trixie/grub-common/grub-mkrescue.1.en.html)

## Collaudo della nuova sessione

La prova in VirtualBox ha usato avvio BIOS, 2 CPU virtuali, 2 GiB di RAM e rete disattivata. Il desktop è comparso a tutto schermo. Nel terminale, i codici dei tasti fisici hanno prodotto `èéòàùì` e, con AltGr, `[]@#`. Il selettore ha cambiato l'interpretazione dello stesso tasto da `è` a `[` con il layout USA. La memoria creata tramite `bezz` è comparsa nella vista Memoria. Il tema scuro è stato verificato durante la stessa prova.

Questa build è stata collaudata in modalità BIOS. L'ISO contiene anche la voce di avvio UEFI. In `dist/` sono disponibili l'ISO, il checksum SHA-256 e le schermate del collaudo.
