import os
from pathlib import Path

import pyarrow as pa
from dora import Node

from optitrack_motive_client import OptiTrackClient


RIGID_BODY_TYPE = pa.struct([
    ("rigid_body_id", pa.int32()),
    ("frame_number", pa.int32()),
    ("timestamp_s", pa.float64()),
    ("tracking_valid", pa.bool_()),
    ("position_xyz", pa.list_(pa.float64(), 3)),
    ("orientation_xyzw", pa.list_(pa.float64(), 4)),
])


def rigid_body_sample(frame, body_id):
    body = frame.rigid_bodies.get(body_id)
    return {
        "rigid_body_id": body_id,
        "frame_number": frame.frame_number,
        "timestamp_s": frame.motive_timestamp_s,
        "tracking_valid": body is not None and body.tracking_valid,
        "position_xyz": body.position_xyz if body is not None else None,
        "orientation_xyzw": body.orientation_xyzw if body is not None else None,
    }


def main():
    node = Node()
    server_ip = os.environ["MOTIVE_SERVER_IP"]
    client_ip = os.environ["MOTIVE_CLIENT_IP"]
    body_id = int(os.environ["MOTIVE_RIGID_BODY_ID"])
    transport = os.environ.get("MOTIVE_TRANSPORT", "unicast")
    last_sequence = None

    with OptiTrackClient(
        server_ip,
        client_ip,
        sdk_path=os.environ.get("MOTIVE_SDK_PATH"),
        project_dir=Path(__file__).resolve().parents[2],
        transport=transport,
    ) as client:
        for event in node:
            if event["type"] == "STOP":
                break
            if event["type"] != "INPUT" or event["id"] != "tick":
                continue
            frame = client.latest_frame()
            if frame is None or frame.sequence == last_sequence:
                continue
            last_sequence = frame.sequence

            sample = rigid_body_sample(frame, body_id)
            node.send_output("rigid_body", pa.array([sample], type=RIGID_BODY_TYPE))
            position = sample["position_xyz"]
            if position is None:
                position = (float("nan"),) * 3
            node.send_output("position_series", pa.array(position, type=pa.float64()))


if __name__ == "__main__":
    main()
