import builtins
import importlib.util
import logging
import socket
from pathlib import Path
from time import monotonic
from types import ModuleType
from typing import Any

from ._sdk import SDK_MODULES

_log = logging.getLogger(__name__)


def load_client(sdk_path: Path) -> Any:
    python_client_dir = sdk_path / "Samples" / "PythonClient"
    if not (sdk_path / "NatNetClient.py").is_file() and python_client_dir.is_dir():
        sdk_path = python_client_dir
    missing = [f"{name}.py" for name in SDK_MODULES if not (sdk_path / f"{name}.py").is_file()]
    if missing:
        raise FileNotFoundError(f"Missing NatNet SDK files in {sdk_path}: {', '.join(missing)}")

    modules: dict[str, ModuleType] = {}

    def import_sdk_dependency(name, globals=None, locals=None, fromlist=(), level=0):
        # The three SDK files use bare imports. Resolve those only for SDK code.
        if level == 0 and name in modules:
            return modules[name]
        return builtins.__import__(name, globals, locals, fromlist, level)

    def log_sdk_output(*values, sep=" ", **_options):
        # The SDK prints on every frame, including with print_level set to zero.
        if _log.isEnabledFor(logging.DEBUG):
            _log.debug("%s", sep.join(map(str, values)).rstrip())

    for name in SDK_MODULES:
        source_path = sdk_path / f"{name}.py"
        spec = importlib.util.spec_from_file_location(f"_optitrack_sdk_{name}", source_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load {name}.py from {sdk_path}")
        module = importlib.util.module_from_spec(spec)
        module.__dict__["__builtins__"] = dict(
            vars(builtins), __import__=import_sdk_dependency, print=log_sdk_output
        )
        # Execute the source verified by SDK registration without consulting a bytecode cache.
        exec(compile(source_path.read_bytes(), str(source_path), "exec"), module.__dict__)
        modules[name] = module

    return modules["NatNetClient"].NatNetClient()


def stop_client(client: Any) -> None:
    client.stop_threads = True
    sockets = [
        (client.command_socket, False),
        (client.data_socket, client.use_multicast),
    ]
    threads = [thread for thread in (client.command_thread, client.data_thread) if thread is not None]
    try:
        for receiver, multicast in sockets:
            if receiver is None or receiver.fileno() == -1:
                continue
            try:
                address, port = receiver.getsockname()
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as wake:
                    if multicast:
                        wake.setsockopt(
                            socket.IPPROTO_IP, socket.IP_MULTICAST_IF,
                            socket.inet_aton(client.local_ip_address),
                        )
                        wake.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 0)
                        wake.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
                        address = client.multicast_address
                    elif address == "0.0.0.0":
                        address = client.local_ip_address
                    # An empty datagram wakes recvfrom without entering the NatNet parser.
                    wake.sendto(b"", (address, port))
            except OSError:
                try:
                    receiver.shutdown(socket.SHUT_RD)
                except OSError:
                    pass
        deadline = monotonic() + 2.5
        for thread in threads:
            if thread.is_alive():
                thread.join(max(0.0, deadline - monotonic()))
    finally:
        for receiver, _ in sockets:
            if receiver is not None:
                receiver.close()

    if any(thread.is_alive() for thread in threads):
        raise TimeoutError("NatNet receiver threads did not stop")
