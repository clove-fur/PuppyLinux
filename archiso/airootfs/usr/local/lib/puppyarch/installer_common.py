"""Shared installer settings and non-destructive block device discovery."""
from dataclasses import dataclass
import json
from pathlib import Path
import pwd
import re
import subprocess

LIB = Path("/usr/local/lib/puppyarch")
CONFIG = Path("/etc/puppyarch")
LOGO = Path("/usr/share/pixmaps/puppyarch-logo.png")
BOOTMNT = "/run/archiso/bootmnt"
DISK = re.compile(r"/dev/(?:sd[a-z]+|vd[a-z]+|xvd[a-z]+|nvme[0-9]+n[0-9]+|mmcblk[0-9]+)\Z")
USERNAME = re.compile(r"[a-z][a-z0-9_-]{0,30}\Z")
HOSTNAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
MIN_DISK = 24 * 1024**3
RESERVED_USERS = {
    "avahi", "colord", "cups", "dbus", "gdm", "geoclue", "git", "greeter", "http",
    "lightdm", "nobody", "ntp", "polkitd", "puppy", "root", "rtkit", "sddm",
    "systemd-network", "systemd-oom", "systemd-resolve", "systemd-timesync",
    "tss", "usbmux", "uuidd",
}

BASE = """base linux linux-firmware intel-ucode amd-ucode grub efibootmgr
networkmanager wpa_supplicant sudo zram-generator e2fsprogs dosfstools
mesa xf86-input-libinput pipewire pipewire-pulse wireplumber rtkit
python python-pyqt6 noto-fonts adwaita-icon-theme nano""".split()


@dataclass(frozen=True)
class Desktop:
    name: str
    description: str
    service: str
    packages: tuple[str, ...]


def desktop(name, description, service, packages):
    return Desktop(name, description, service, tuple(packages.split()))


DESKTOPS = {
    "plasma": desktop("KDE Plasma 6", "Wayland, Dolphin en Konsole", "sddm.service",
        """plasma-desktop plasma-workspace kwin plasma-nm plasma-pa polkit-kde-agent
        kscreen sddm xorg-server xorg-xwayland dolphin konsole breeze gtk3
        xdg-desktop-portal-kde quickshell matugen"""),
    "gnome": desktop("GNOME", "Wayland, Nautilus en Console", "gdm.service",
        """gdm gnome-shell gnome-session gnome-settings-daemon gnome-control-center
        nautilus gnome-console gnome-keyring xorg-xwayland xdg-desktop-portal-gnome"""),
    "cosmic": desktop("COSMIC", "Wayland, tiling en COSMIC Terminal", "cosmic-greeter.service",
        """cosmic-session cosmic-files cosmic-terminal cosmic-text-editor
        cosmic-settings cosmic-greeter"""),
    "xfce": desktop("Xfce", "X11, Whisker Menu en Thunar", "lightdm.service",
        """lightdm lightdm-gtk-greeter xorg-server xfce4-session xfce4-panel
        xfce4-settings xfdesktop xfwm4 xfce4-terminal xfce4-whiskermenu-plugin
        xfce4-pulseaudio-plugin thunar gvfs picom plank mate-polkit
        network-manager-applet xdg-desktop-portal-gtk"""),
    "hyprland": desktop("Hyprland", "Wayland, Waybar en SwayNC", "greetd.service",
        """hyprland xorg-xwayland hyprpaper hypridle hyprlock waybar swaync
        wofi greetd greetd-tuigreet foot thunar gvfs xdg-desktop-portal-hyprland
        xdg-desktop-portal-gtk polkit-kde-agent network-manager-applet"""),
}
STYLES = {
    "frosty": ("Frosty Glass", "Matglas met korrel", 0.65),
    "liquid": ("Liquid Glass", "Glanzend vloeibaar glas", 0.35),
    "matte": ("Matte", "Dekkend espressobruin", 1.0),
    "clear": ("Clear", "Helder glas met een dunne rand", 0.50),
}


def capture(args):
    return subprocess.run(args, check=True, text=True, capture_output=True,
                          timeout=20).stdout.strip()


def block_tree():
    return json.loads(capture([
        "lsblk", "--json", "--tree", "--paths", "--bytes",
        "--output", "NAME,TYPE,MAJ:MIN,SIZE,RO,MOUNTPOINTS,MODEL,SERIAL,TRAN",
    ]))["blockdevices"]


def descendants(device):
    yield device
    for child in device.get("children", ()):
        yield from descendants(child)


def live_ancestors():
    live_dev = capture(["findmnt", "--noheadings", "--mountpoint", BOOTMNT,
                        "--output", "MAJ:MIN"])
    node = Path("/dev/block", live_dev)
    if not re.fullmatch(r"[0-9]+:[0-9]+", live_dev) or not node.is_block_device():
        raise ValueError("Het originele live-medium kon niet veilig worden vastgesteld.")
    kind = capture(["lsblk", "--nodeps", "--noheadings", "--raw",
                    "--output", "TYPE", str(node)])
    if kind not in {"disk", "part", "rom"}:
        raise ValueError("Start direct vanaf het PuppyArch-medium of via een virtueel dvd-station.")
    return set(capture([
        "lsblk", "--inverse", "--list", "--noheadings", "--raw",
        "--output", "MAJ:MIN", str(node),
    ]).splitlines())


def disk_sequence(path):
    return int(Path("/sys/class/block", Path(path).name, "diskseq").read_text())


def available_disks():
    protected = live_ancestors()
    result = []
    for device in block_tree():
        name = device["name"]
        if device["type"] != "disk" or not DISK.fullmatch(name):
            continue
        if not isinstance(device["ro"], bool) or device["ro"] or device["size"] < MIN_DISK:
            continue
        try:
            in_use = any(
                node["maj:min"] in protected
                or any(node.get("mountpoints") or ())
                or node["type"] not in {"disk", "part"}
                or any(Path("/sys/class/block", Path(node["name"]).name, "holders").iterdir())
                for node in descendants(device)
            )
            if in_use:
                continue
            sequence = disk_sequence(name)
        except FileNotFoundError:
            continue
        result.append({**device, "diskseq": sequence})
    return result


def validate_request(data):
    keys = {"disk", "diskseq", "desktop", "style", "username", "hostname", "password", "confirm"}
    if not isinstance(data, dict) or set(data) != keys:
        raise ValueError("Ongeldige installatieopdracht.")
    if type(data["diskseq"]) is not int or data["diskseq"] <= 0:
        raise ValueError("Ongeldige schijfidentiteit.")
    if any(not isinstance(data[key], str) for key in keys - {"diskseq"}):
        raise ValueError("Ongeldige tekst in installatieopdracht.")
    if not DISK.fullmatch(data["disk"]) or data["confirm"] != "WIS " + data["disk"]:
        raise ValueError("De bevestiging voor het wissen komt niet overeen.")
    if data["desktop"] not in DESKTOPS or data["style"] not in STYLES:
        raise ValueError("Onbekende desktop of materiaalstijl.")
    if not USERNAME.fullmatch(data["username"]):
        raise ValueError("Gebruik een gebruikersnaam met kleine letters, cijfers, _ of -, beginnend met een letter.")
    if data["username"] in RESERVED_USERS:
        raise ValueError("Kies een gebruikersnaam die vrij is voor een persoonlijk account.")
    try:
        pwd.getpwnam(data["username"])
    except KeyError:
        pass
    else:
        raise ValueError("Die naam wordt al gebruikt door een account op dit systeem.")
    if not HOSTNAME.fullmatch(data["hostname"]):
        raise ValueError("Gebruik een hostnaam van 1-63 kleine letters, cijfers en koppeltekens.")
    password = data["password"]
    if not 10 <= len(password) <= 128 or any(ord(char) < 32 or ord(char) == 127 for char in password):
        raise ValueError("Voer een wachtwoord van 10-128 tekens zonder besturingstekens in.")
    return data


def package_plan(key):
    return sorted(set(BASE) | set(DESKTOPS[key].packages))
