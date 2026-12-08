# PuppyArch Linux 1.0 (Cocoa)

PuppyArch is een x86_64-distributie op basis van Arch Linux. Dit deel van de repository bevat het live-systeem, het ISO-buildproces en de grafische installer. Het live-systeem gebruikt Xfce. De installer haalt actuele, ondertekende pakketten uit de officiële Arch-repositories.

## Bouwen

Gebruik een bijgewerkte Arch Linux-host op x86_64. Reserveer ongeveer 20 GiB voor het ISO-buildproces. De build vraagt rootrechten voor Archiso.

```bash
sudo pacman -Syu archiso libisoburn squashfs-tools dosfstools mtools diffutils
sudo ./build.sh
./verify-build.sh out/puppyarch-1.0-x86_64.iso
```

De ISO en het SHA-256-bestand komen in `out/`. Elke build krijgt een tijdelijke werkmap onder `work/`. Bij een fout blijft die map beschikbaar. Omdat Arch rolling release is, kan een nieuwe build andere pakketversies bevatten. De ISO-structuurcontrole controleert BIOS- en UEFI-entries, kernel, initramfs en de inhoud van de live-overlay.

Via GitHub Actions kan de build handmatig worden gestart met **Build PuppyArch ISO** en **Run workflow**. De workflow maakt na een geslaagde build de ISO en de SHA-256-checksum beschikbaar als artifact.

## Live en installeren

1. Start de ISO op in een virtuele machine met minstens 4 GiB RAM en een lege virtuele schijf van minstens 32 GiB. De ISO ondersteunt x86_64 BIOS en 64-bit UEFI met uitgeschakelde Secure Boot.
2. Open **PuppyArch installeren** via het bureaublad of het Xfce-menu en verbind de live-sessie met internet.
3. Kies de doel-schijf, desktop en materiaalstijl. Vul een gebruikersnaam, computernaam en wachtwoord in. Controleer het model, schijfpad en de getoonde capaciteit.
4. Typ de gevraagde bevestiging. Alle partities op die doelschijf worden gewist. De installer controleert vóór het wissen of de mirror de gevraagde pakketten kan leveren en verifieert de identiteit van de schijf opnieuw.
5. Herstart na de succesmelding. Verwijder het live-medium. Bij UEFI kan de schijf als generiek UEFI-apparaat in het opstartmenu verschijnen omdat GRUB de standaard EFI-fallback op de doel-ESP gebruikt.

Laat het live-medium aangesloten tijdens de installatie. De bootloader schakelt Archiso's automatische kopie naar RAM uit, zodat de installer het fysieke live-medium kan herkennen en uitsluiten.

De installatie is online en gebruikt de volledige schijf. De installer maakt een GPT met een BIOS-bootpartitie, een EFI-systeempartitie en een ext4-rootpartitie. BIOS installeert GRUB alleen op de geselecteerde schijf. UEFI schrijft naar de eigen EFI-partitie en gebruikt geen firmware-NVRAM. Externe of interne standaardschijven werken via een directe live-bootroute. Voor een opstartmethode die het live-medium via een virtueel blokapparaat aanbiedt, blokkeert de installer de schijfselectie. Handmatige partitie-indeling, dual boot op dezelfde schijf, disk-encryptie en Secure Boot vallen buiten deze installer.

## Desktops en materiaal

| Keuze | Sessie | Inlogbeheer |
| --- | --- | --- |
| KDE Plasma 6 | Wayland | SDDM |
| GNOME | Wayland | GDM |
| COSMIC | Wayland | COSMIC Greeter |
| Xfce | X11 | LightDM |
| Hyprland | Wayland | greetd en tuigreet |

De installer bewaart de gekozen stijl in `/etc/puppyarch/style.json`. **PuppyArch-materiaal** opent de vier previews vanuit de live-sessie of het geïnstalleerde systeem. Op Xfce past de app ook de paneelachtergrond aan. De preview tekent korrel en highlights lokaal in Qt. De volledige desktopintegraties, shell-uitbreidingen, systeemthema's en compositor-shaders horen bij Deel 3.

De Cocoa-mascotte is opgenomen als PNG en SVG in `archiso/airootfs/usr/share/pixmaps/`. Het PNG-bestand is de asset die de live-apps en het geïnstalleerde systeem lezen.

## Architectuur en geheugen

- `archiso/` bevat het volledige buildprofiel. Pacman verifieert pakkethandtekeningen. Systemd start een lokale Xfce-sessie als gebruiker `puppy`.
- De PyQt6-interface draait zonder rootrechten. Polkit staat de vaste helper toe voor de actieve, lokale live-gebruiker. De helper kan maar één installatie tegelijk uitvoeren, leest de aanvraag van stdin en valideert alle velden opnieuw.
- Het live-medium en schijven met actieve mounts of opslaglagen zijn uitgesloten. De installer vergelijkt het Linux-schijfvolgnummer zowel vóór als tijdens wijzigingen. Aanmeldwachtwoorden verschijnen niet in commandoargumenten of logs.
- Live en geïnstalleerd gebruiken zram met zstd, maximaal 4 GiB gecomprimeerde logische swap, plus afstemming van swappiness en page-cluster. Plasma gebruikt een uitgeschakelde Baloo-indexer. GNOME blokkeert LocalSearch- en oudere Tracker-services met user-unit-masks. Er start geen eigen Python-daemon.
- Streefwaarden zijn minder dan 2,0 GB idle en ongeveer 700 MB voor Xfce en Hyprland. Meet per desktop in de uiteindelijke configuratie. De verhouding tussen kernelgeheugen, GPU-reserveringen en achtergrondprocessen varieert per machine.

## Controle

```bash
QT_QPA_PLATFORM=offscreen python -B -m unittest discover -s tests -v
```

Voor een volledige releasetest, start de ISO in BIOS en UEFI. Installeer alle vijf desktops afzonderlijk op lege 32 GiB-testschijven, herstart zonder ISO en controleer netwerk, audio, sessie, gebruikersaanmelding, zram en stijlkeuze. Vergelijk bij een test met twee extra schijven de partitietabellen en UUID's vóór en na installatie, zodat alleen de geselecteerde virtuele testschijf verandert. Meet het idle-geheugen twee minuten na aanmelding met alle vensters gesloten.

```bash
free -b
zramctl
awk '/MemTotal:/ { total=$2 } /MemAvailable:/ { available=$2 } END { printf "In gebruik: %.1f MB\n", (total-available)*1024/1000000 }' /proc/meminfo
```

Bij fouten staat de uitvoer in het installatievenster. Na succes staat het systeemlogboek op `/var/log/puppyarch-install.log` op de doelschijf. Voor buildfouten opent de uitvoer met de mislukte stap en het pad naar de werkmap.
