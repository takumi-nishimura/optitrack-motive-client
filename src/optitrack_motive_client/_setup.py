import argparse
from pathlib import Path
from zipfile import BadZipFile

from ._sdk import DEFAULT_SDK_VERSION, SDK_ARCHIVES, install_sdk


def main() -> int:
    parser = argparse.ArgumentParser(description="Register a downloaded Acuity NatNet SDK ZIP for this project")
    parser.add_argument("--from-zip", required=True, type=Path, metavar="ZIP", help="Downloaded NatNet SDK ZIP")
    parser.add_argument(
        "--version",
        choices=("latest", *SDK_ARCHIVES),
        default="latest",
        help=f"SDK version to register (latest supported: {DEFAULT_SDK_VERSION})",
    )
    parser.add_argument(
        "--project-dir", type=Path, default=Path.cwd(), help="App project directory (default: current directory)"
    )
    args = parser.parse_args()
    version = DEFAULT_SDK_VERSION if args.version == "latest" else args.version

    try:
        sdk_dir = install_sdk(args.from_zip.expanduser(), args.project_dir.expanduser().resolve(), version)
    except (OSError, ValueError, BadZipFile, KeyError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")

    print(f"Registered NatNet SDK {version} at {sdk_dir}")
    return 0
