import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from zipfile import ZipFile

from optitrack_motive_client import OptiTrackClient
from optitrack_motive_client._sdk import SDK_ARCHIVES, SDK_MODULES, install_sdk, registered_sdk_path


class SdkSetupTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.project = self.root / "app"
        self.project.mkdir()
        self.archive = self.root / "sdk.zip"
        modules = [f"# {module}\n".encode() for module in SDK_MODULES]
        with ZipFile(self.archive, "w") as archive:
            for module, payload in zip(SDK_MODULES, modules, strict=True):
                archive.writestr(f"NatNetSDK/Samples/PythonClient/{module}.py", payload)
            archive.writestr("NatNetSDK/License_OptiTrack_Plugin.pdf", b"test license")

        self.digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        module_digest = hashlib.sha256(b"".join(hashlib.sha256(payload).digest() for payload in modules))
        self.enterContext(patch.dict(SDK_ARCHIVES, {"4.5.0": (self.digest, module_digest.hexdigest())}))

    def test_install_keeps_version_and_is_scoped_to_project(self):
        sdk_path = install_sdk(self.archive, self.project, "4.5.0")
        self.assertEqual(install_sdk(self.archive, self.project, "4.5.0"), sdk_path)
        self.assertEqual(registered_sdk_path(self.project), sdk_path)
        self.assertTrue((sdk_path / "License_OptiTrack_Plugin.pdf").is_file())
        registration = json.loads((sdk_path.parent / "sdk.json").read_text())
        self.assertEqual(registration, {"version": "4.5.0", "sha256": self.digest})
        with self.assertRaisesRegex(FileNotFoundError, "optitrack-setup"):
            registered_sdk_path(self.root)

    def test_wrong_zip_does_not_replace_registration(self):
        sdk_path = install_sdk(self.archive, self.project, "4.5.0")
        with self.assertRaisesRegex(ValueError, "ZIP does not match"):
            install_sdk(self.archive, self.project, "4.5.1")
        self.assertEqual(registered_sdk_path(self.project), sdk_path)

    def test_changed_managed_python_files_are_rejected(self):
        sdk_path = install_sdk(self.archive, self.project, "4.5.0")
        (sdk_path / "NatNetClient.py").write_bytes(b"# changed\n")
        with self.assertRaisesRegex(ValueError, "SDK files have changed"):
            registered_sdk_path(self.project)

    def test_client_uses_registration_unless_path_is_explicit(self):
        sdk_path = install_sdk(self.archive, self.project, "4.5.0").resolve()
        fake_sdk = Mock()
        fake_sdk.run.return_value = True
        with (
            patch("optitrack_motive_client.client.load_client", return_value=fake_sdk) as load_client,
            patch("optitrack_motive_client.client.stop_client"),
        ):
            with OptiTrackClient("127.0.0.1", "127.0.0.1", project_dir=self.project):
                load_client.assert_called_once_with(sdk_path)
            load_client.reset_mock()
            with OptiTrackClient("127.0.0.1", "127.0.0.1", project_dir=self.root, sdk_path=self.project):
                load_client.assert_called_once_with(self.project.resolve())
