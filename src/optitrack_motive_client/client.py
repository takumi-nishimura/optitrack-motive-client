from __future__ import annotations

import math
from collections import deque
from ipaddress import IPv4Address
from pathlib import Path
from threading import Condition, Lock, current_thread
from time import monotonic_ns
from types import MappingProxyType
from typing import Any, Literal

from ._natnet import load_client, stop_client
from ._sdk import registered_sdk_path
from .frame import Frame, FrameBatch, RigidBody


class OptiTrackClient:
    """Share immutable Motive frames across application threads."""

    def __init__(
        self,
        server_ip: str,
        client_ip: str,
        *,
        sdk_path: str | Path | None = None,
        project_dir: str | Path | None = None,
        transport: Literal["unicast", "multicast"] = "unicast",
        frame_buffer_capacity: int = 1,
    ) -> None:
        if type(frame_buffer_capacity) is not int or frame_buffer_capacity < 1:
            raise ValueError("frame_buffer_capacity must be a positive integer")
        if transport not in ("unicast", "multicast"):
            raise ValueError(f"Unsupported transport: {transport}")
        self._server_ip = str(IPv4Address(server_ip))
        local = IPv4Address(client_ip)
        if local.is_unspecified or local.is_multicast:
            raise ValueError("client_ip must identify a local IPv4 interface")
        self._client_ip = str(local)
        self._sdk_path = Path(sdk_path).expanduser().resolve() if sdk_path is not None else None
        self._project_dir = Path(project_dir).expanduser().resolve() if project_dir is not None else Path.cwd()
        self._transport = transport
        self._lifecycle = Lock()
        self._updated = Condition()
        self._sdk_client: Any = None
        self._latest: Frame | None = None
        self._frames: deque[Frame] = deque(maxlen=frame_buffer_capacity)
        self._started = False
        self._closed = False

    def start(self) -> None:
        with self._lifecycle:
            with self._updated:
                if self._started or self._closed:
                    raise RuntimeError("Use a new OptiTrackClient for another session")
            sdk_path = self._sdk_path if self._sdk_path is not None else registered_sdk_path(self._project_dir)
            client = load_client(sdk_path)
            client.set_server_address(self._server_ip)
            client.set_client_address(self._client_ip)
            client.set_use_multicast(self._transport == "multicast")
            client.set_print_level(0)
            client.new_frame_with_data_listener = self._publish
            self._sdk_client = client
            with self._updated:
                self._started = True
            try:
                if not client.run():
                    raise ConnectionError("Could not start the NatNet client")
            except BaseException as error:
                self._close()
                if isinstance(error, SystemExit):
                    raise ConnectionError("Could not open the NatNet sockets") from error
                raise

    def _publish(self, payload: dict[str, Any]) -> None:
        received_ns = monotonic_ns()
        if self._transport == "multicast" and current_thread() is not self._sdk_client.data_thread:
            return

        bodies = {}
        for body in payload["mocap_data"].rigid_body_data.rigid_body_list:
            valid = bool(body.tracking_valid)
            bodies[body.id_num] = RigidBody(
                id=body.id_num,
                tracking_valid=valid,
                position_xyz=tuple(body.pos) if valid else None,
                orientation_xyzw=tuple(body.rot) if valid else None,
            )
        frozen_bodies = MappingProxyType(bodies)
        with self._updated:
            if self._closed:
                return
            latest = self._latest
            if latest is not None and received_ns < latest.received_monotonic_ns:
                return
            self._latest = Frame(
                sequence=1 if latest is None else latest.sequence + 1,
                frame_number=payload["frame_number"],
                motive_timestamp_s=payload["timestamp"],
                received_monotonic_ns=received_ns,
                rigid_bodies=frozen_bodies,
            )
            self._frames.append(self._latest)
            self._updated.notify_all()

    def latest_frame(self) -> Frame | None:
        """Return the current snapshot without waiting for network input."""
        with self._updated:
            return self._latest

    def read_frame(self, *, timeout: float, after: int | None = None) -> Frame:
        """Wait for the latest snapshot or one newer than the given sequence."""
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("timeout must be finite and non-negative")

        def ready() -> bool:
            latest = self._latest
            return self._closed or (latest is not None and (after is None or latest.sequence > after))

        with self._updated:
            if not self._started or self._closed:
                raise RuntimeError("OptiTrackClient is not receiving")
            if not self._updated.wait_for(ready, timeout):
                raise TimeoutError("No new NatNet frame before the timeout")
            if self._latest is None:
                raise RuntimeError("OptiTrackClient closed while waiting for a frame")
            return self._latest

    def read_frames(self, *, after: int, timeout: float) -> FrameBatch:
        """Read retained frames newer than a caller-owned sequence cursor.

        Use after=0 to read from the beginning of this session. This read is
        non-destructive: control and recording readers do not share a cursor.
        missed_frames counts locally published frames that have been evicted
        before this cursor could read them, not packets lost before publication.
        """
        if type(after) is not int or after < 0:
            raise ValueError("after must be a non-negative integer sequence")
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("timeout must be finite and non-negative")

        def ready() -> bool:
            return self._closed or (self._latest is not None and self._latest.sequence > after)

        with self._updated:
            if not self._started or self._closed:
                raise RuntimeError("OptiTrackClient is not receiving")
            if not self._updated.wait_for(ready, timeout):
                raise TimeoutError("No new NatNet frame before the timeout")
            if self._closed:
                raise RuntimeError("OptiTrackClient closed while waiting for a frame")
            frames = tuple(frame for frame in self._frames if frame.sequence > after)
            return FrameBatch(
                frames=frames,
                missed_frames=max(0, frames[0].sequence - after - 1),
            )

    def close(self) -> None:
        with self._lifecycle:
            self._close()

    def _close(self) -> None:
        with self._updated:
            self._closed = True
            self._latest = None
            self._frames.clear()
            self._updated.notify_all()
        if self._sdk_client is not None:
            stop_client(self._sdk_client)
            self._sdk_client = None

    def __enter__(self) -> OptiTrackClient:
        self.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
