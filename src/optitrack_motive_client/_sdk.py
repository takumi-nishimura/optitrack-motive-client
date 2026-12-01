import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SDK_MODULES = ("DataDescriptions", "MoCapData", "NatNetClient")
# The Acuity Windows ZIPs differ but contain the same three Python modules.
_PYTHON_45_SHA256 = "d33b131e25631cc7712d372a0f04403f9e4e9754621aed8e33f41470a246b78b"
SDK_ARCHIVES = {
    "4.5.0": ("0dd82ee2480b918c1d4c87880ddb8c93ff26219fd764ef24b5564124d53651ba", _PYTHON_45_SHA256),
    "4.5.1": ("e8e8b061f09bfb69b6ad232efb1f01b3432a115c17a720b4551a5ccb105ce599", _PYTHON_45_SHA256),
}
DEFAULT_SDK_VERSION = max(SDK_ARCHIVES, key=lambda version: tuple(map(int, version.split("."))))
_STATE_DIR = ".optitrack"
_REGISTRATION = "sdk.json"
_LICENSE_FILE = "License_OptiTrack_Plugin.pdf"
_ARCHIVE_FILES = (_LICENSE_FILE, *(f"Samples/PythonClient/{module}.py" for module in SDK_MODULES))


def _validate_sdk_files(sdk_dir: Path, expected_digest: str) -> None:
    # Hash each module separately so boundaries cannot change the combined digest.
    digest = hashlib.sha256()
    try:
        for module in SDK_MODULES:
            with (sdk_dir / f"{module}.py").open("rb") as source:
                digest.update(hashlib.file_digest(source, "sha256").digest())
    except FileNotFoundError as error:
        raise ValueError(f"Missing NatNet SDK file: {error.filename}. Run optitrack-setup again.") from error
    if digest.hexdigest() != expected_digest:
        raise ValueError(f"NatNet SDK files have changed in {sdk_dir}. Remove that directory and run optitrack-setup again.")


def install_sdk(zip_path: Path, project_dir: Path, version: str) -> Path:
    state_dir = project_dir / _STATE_DIR
    with zip_path.open("rb") as source:
        archive_digest, module_digest = SDK_ARCHIVES[version]
        digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != archive_digest:
            raise ValueError(f"ZIP does not match the Acuity NatNet SDK {version} download (SHA-256: {digest})")

        state_dir.mkdir(exist_ok=True)
        try:
            with (state_dir / ".gitignore").open("x", encoding="utf-8") as ignore_file:
                ignore_file.write("*\n")
        except FileExistsError:
            pass

        sdk_dir = state_dir / digest
        with TemporaryDirectory(dir=state_dir) as temp_dir:
            staging = Path(temp_dir)
            if not sdk_dir.exists():
                staged_sdk = staging / "sdk"
                staged_sdk.mkdir()
                source.seek(0)
                with ZipFile(source) as archive:
                    for member in _ARCHIVE_FILES:
                        payload = archive.read(f"NatNetSDK/{member}")
                        (staged_sdk / Path(member).name).write_bytes(payload)
                try:
                    staged_sdk.rename(sdk_dir)
                except OSError:
                    if not sdk_dir.is_dir():
                        raise

            try:
                _validate_sdk_files(sdk_dir, module_digest)
            except ValueError as error:
                raise ValueError(f"Registered SDK files are invalid in {sdk_dir}. Remove that directory and retry.") from error
            if not (sdk_dir / _LICENSE_FILE).is_file():
                raise ValueError(f"Missing NatNet SDK license in {sdk_dir}. Remove that directory and retry.")

            registration = staging / _REGISTRATION
            entry = {"version": version, "sha256": digest}
            registration.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
            registration.replace(state_dir / _REGISTRATION)

    return sdk_dir


def registered_sdk_path(project_dir: Path) -> Path:
    state_dir = project_dir / _STATE_DIR
    registration = state_dir / _REGISTRATION
    try:
        entry = json.loads(registration.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise FileNotFoundError(
            f"No NatNet SDK registered for {project_dir}. "
            "Run optitrack-setup --from-zip ZIP in the project directory or pass an explicit SDK path."
        ) from error
    except ValueError as error:
        raise ValueError(f"Invalid SDK registration in {registration}. Run optitrack-setup again.") from error

    version = entry.get("version") if isinstance(entry, dict) else None
    release = SDK_ARCHIVES.get(version) if isinstance(version, str) else None
    if release is None or entry.get("sha256") != release[0]:
        raise ValueError(f"Invalid SDK registration in {registration}. Run optitrack-setup again.")
    archive_digest, module_digest = release
    sdk_dir = state_dir / archive_digest
    _validate_sdk_files(sdk_dir, module_digest)
    return sdk_dir
