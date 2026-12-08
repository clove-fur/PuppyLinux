import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "archiso/airootfs"

def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


ui = load("puppyarch_ui", OVERLAY / "usr/local/bin/puppyarch-installer")
backend = load("puppyarch_backend", OVERLAY / "usr/local/lib/puppyarch/install-backend")
import installer_common as common
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.request = {
            "disk": "/dev/vda", "diskseq": 5, "desktop": "xfce", "style": "clear",
            "username": "cocoa", "hostname": "puppy-home", "password": "cocoa test 123",
            "confirm": "WIS /dev/vda",
        }

    def test_all_desktop_and_style_pairs(self):
        for desktop in common.DESKTOPS:
            for style in common.STYLES:
                with self.subTest(desktop=desktop, style=style):
                    req = dict(self.request, desktop=desktop, style=style)
                    self.assertIs(common.validate_request(req), req)
                    self.assertIn("linux", common.package_plan(desktop))

    def test_rejects_malformed_input(self):
        for key, value in (("disk", "/dev/vda1"), ("diskseq", True), ("confirm", "YES"),
                           ("desktop", "unknown"), ("style", "unknown"),
                           ("username", "root"), ("username", "puppy"), ("hostname", "-host"),
                           ("password", "pass\nword 12345"), ("password", "short")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                common.validate_request(dict(self.request, **{key: value}))

    def test_disk_sequence_must_match(self):
        with patch.object(backend, "available_disks", return_value=[
            {"name": "/dev/vda", "diskseq": 8}, {"name": "/dev/vdb", "diskseq": 5},
        ]), self.assertRaises(ValueError):
            backend.ensure_available(self.request)

    def test_partition_names(self):
        for disk, root in (("/dev/sda", "/dev/sda3"), ("/dev/vda", "/dev/vda3"),
                           ("/dev/nvme0n1", "/dev/nvme0n1p3"), ("/dev/mmcblk0", "/dev/mmcblk0p3")):
            self.assertEqual(backend.partition_name(disk, 3), root)

    def test_os_release_write_replaces_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "upstream").write_text("upstream")
            (path / "os-release").symlink_to("upstream")
            backend.put(path, "os-release", "cocoa")
            self.assertEqual((path / "os-release").read_text(), "cocoa")
            self.assertEqual((path / "upstream").read_text(), "upstream")


class QtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication([])

    def test_interactive_style_previews_and_settings(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(ui, "CONFIG", OVERLAY / "etc/puppyarch"), \
                patch.object(ui, "LOGO", OVERLAY / "usr/share/pixmaps/puppyarch-logo.png"), \
                patch.object(ui, "QSettings", return_value=QSettings(
                    str(Path(temp) / "settings.ini"), QSettings.Format.IniFormat)), \
                patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "test"}):
            widget = ui.Installer(True)
            widget.show()
            try:
                for key in common.STYLES:
                    widget.styles.setCurrentIndex(widget.styles.findData(key))
                    self.app.processEvents()
                    self.assertEqual(widget.preview.style_key, key)
                    self.assertFalse(widget.preview.grab().isNull())
                widget.apply_style()
                self.assertEqual(widget.settings.value("material"), "clear")
            finally:
                widget.close()

    def test_disk_discovery_failure_disables_install(self):
        with patch.object(ui, "available_disks", side_effect=ValueError("test")), \
                patch.object(ui, "CONFIG", OVERLAY / "etc/puppyarch"), \
                patch.object(ui, "LOGO", OVERLAY / "usr/share/pixmaps/puppyarch-logo.png"):
            widget = ui.Installer(False)
            self.assertFalse(widget.start.isEnabled())
            self.assertEqual(widget.desktops.count(), 5)
            widget.close()
