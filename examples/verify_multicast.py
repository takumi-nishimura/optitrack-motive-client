import argparse
import math
import sys
from time import monotonic

from optitrack_motive_client import OptiTrackClient


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify NatNet Multicast Rigid Body reception")
    parser.add_argument("server_ip", help="Motive PC IPv4 address")
    parser.add_argument("client_ip", help="Receiving interface IPv4 address")
    parser.add_argument("--sdk-path", required=True, help="SDK Samples/PythonClient directory")
    parser.add_argument("--timeout", type=float, default=5.0, help="Frame wait time in seconds")
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a positive finite number")

    try:
        with OptiTrackClient(
            args.server_ip, args.client_ip, sdk_path=args.sdk_path, transport="multicast"
        ) as client:
            deadline = monotonic() + args.timeout
            sequence = None
            while (remaining := deadline - monotonic()) > 0:
                try:
                    frame = client.read_frame(timeout=remaining, after=sequence)
                except TimeoutError:
                    break
                sequence = frame.sequence
                for body in frame.rigid_bodies.values():
                    if body.tracking_valid:
                        print(f"PASS: multicast data frame={frame.frame_number}, tracked rigid_body_id={body.id}")
                        return 0
    except KeyboardInterrupt:
        return 130

    if sequence is None:
        print("FAIL: no frame received on the NatNet multicast data channel", file=sys.stderr)
        return 1
    print("FAIL: frames received, but no valid Rigid Body pose", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
