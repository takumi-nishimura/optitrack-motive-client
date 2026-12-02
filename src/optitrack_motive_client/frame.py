from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RigidBody:
    id: int
    tracking_valid: bool
    position_xyz: tuple[float, float, float] | None
    orientation_xyzw: tuple[float, float, float, float] | None


@dataclass(frozen=True, slots=True)
class Frame:
    sequence: int
    frame_number: int
    motive_timestamp_s: float
    received_monotonic_ns: int
    rigid_bodies: Mapping[int, RigidBody]


@dataclass(frozen=True, slots=True)
class FrameBatch:
    """Retained frames in sequence order and the locally evicted count."""

    frames: tuple[Frame, ...]
    missed_frames: int
