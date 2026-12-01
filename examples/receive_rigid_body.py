import argparse

from optitrack_motive_client import OptiTrackClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Print tracked NatNet rigid bodies")
    parser.add_argument("server_ip", help="Motive PC IPv4 address")
    parser.add_argument("client_ip", help="Receiving interface IPv4 address")
    parser.add_argument("--sdk-path", help="Override the registered SDK with an extracted SDK directory")
    parser.add_argument("--project-dir", help="App project directory (default: current directory)")
    parser.add_argument("--transport", choices=("unicast", "multicast"), default="unicast")
    args = parser.parse_args()

    try:
        with OptiTrackClient(
            args.server_ip, args.client_ip,
            sdk_path=args.sdk_path, project_dir=args.project_dir, transport=args.transport,
        ) as client:
            frame = client.read_frame(timeout=5)
            while True:
                for body in frame.rigid_bodies.values():
                    if body.tracking_valid:
                        print(f"id={body.id} pos={body.position_xyz} rot={body.orientation_xyzw}")
                frame = client.read_frame(timeout=5, after=frame.sequence)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
