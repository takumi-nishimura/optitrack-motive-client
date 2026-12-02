import unittest
from threading import Event, Thread, current_thread
from types import SimpleNamespace
from unittest.mock import Mock, patch

from optitrack_motive_client import OptiTrackClient


def payload(number, tracked=True):
    body = SimpleNamespace(
        id_num=1, tracking_valid=tracked, pos=[0.1, 0.2, 0.3], rot=[0.0, 0.0, 0.0, 1.0]
    )
    return {
        "frame_number": number,
        "timestamp": number / 240,
        "mocap_data": SimpleNamespace(
            rigid_body_data=SimpleNamespace(rigid_body_list=[body])
        ),
    }


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.sdk = Mock()
        self.sdk.run.return_value = True
        loader = patch("optitrack_motive_client.client.load_client", return_value=self.sdk)
        stop = patch("optitrack_motive_client.client.stop_client")
        self.addCleanup(loader.stop)
        self.addCleanup(stop.stop)
        loader.start()
        self.stop = stop.start()

    def make_client(self, **options):
        client = OptiTrackClient("127.0.0.1", "127.0.0.1", sdk_path="unused", **options)
        self.addCleanup(client.close)
        return client

    def test_immutable_snapshot_and_tracking_loss(self):
        client = self.make_client()
        self.assertIsNone(client.latest_frame())
        client.start()
        self.sdk.set_use_multicast.assert_called_once_with(False)
        received = payload(1)
        self.sdk.new_frame_with_data_listener(received)
        first = client.read_frame(timeout=0)
        received["mocap_data"].rigid_body_data.rigid_body_list[0].pos[0] = 9.0
        self.assertEqual(first.rigid_bodies[1].position_xyz, (0.1, 0.2, 0.3))
        with self.assertRaises(TypeError):
            first.rigid_bodies[1] = None

        self.sdk.new_frame_with_data_listener(payload(2, tracked=False))
        second = client.read_frame(timeout=0, after=first.sequence)
        self.assertEqual(second.sequence, first.sequence + 1)
        self.assertGreaterEqual(second.received_monotonic_ns, first.received_monotonic_ns)
        self.assertFalse(second.rigid_bodies[1].tracking_valid)
        self.assertIsNone(second.rigid_bodies[1].position_xyz)
        self.assertIsNone(second.rigid_bodies[1].orientation_xyzw)

    def test_wait_requires_a_new_frame_and_close_releases_reader(self):
        client = self.make_client()
        client.start()
        with self.assertRaises(TimeoutError):
            client.read_frame(timeout=0)
        self.sdk.new_frame_with_data_listener(payload(1))
        after = client.latest_frame().sequence
        with self.assertRaises(TimeoutError):
            client.read_frame(timeout=0, after=after)

        entered = Event()
        errors = []

        def read():
            entered.set()
            try:
                client.read_frame(timeout=3, after=after)
            except RuntimeError as error:
                errors.append(error)

        worker = Thread(target=read, daemon=True)
        worker.start()
        self.assertTrue(entered.wait(1))
        client.close()
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertIsNone(client.latest_frame())
        client.close()
        self.stop.assert_called_once_with(self.sdk)

    def test_multicast_uses_the_data_socket(self):
        with self.make_client(transport="multicast") as client:
            self.sdk.set_use_multicast.assert_called_once_with(True)
            self.sdk.new_frame_with_data_listener(payload(1))
            self.assertIsNone(client.latest_frame())
            self.sdk.data_thread = current_thread()
            self.sdk.new_frame_with_data_listener(payload(2))
            self.assertEqual(client.read_frame(timeout=0).frame_number, 2)

    def test_sdk_socket_failure_closes_partial_session(self):
        client = self.make_client()
        self.sdk.run.side_effect = SystemExit(1)
        with self.assertRaises(ConnectionError):
            client.start()
        self.stop.assert_called_once_with(self.sdk)
        self.assertIsNone(client.latest_frame())

    def test_buffered_reads_preserve_order_and_independent_cursors(self):
        client = self.make_client(frame_buffer_capacity=4)
        client.start()
        for number in (10, 11, 13):
            self.sdk.new_frame_with_data_listener(payload(number))
        batch = client.read_frames(after=0, timeout=0)
        self.assertEqual([frame.sequence for frame in batch.frames], [1, 2, 3])
        self.assertEqual([frame.frame_number for frame in batch.frames], [10, 11, 13])
        self.assertEqual(batch.missed_frames, 0)
        self.assertEqual(client.latest_frame(), batch.frames[-1])
        self.assertEqual(client.read_frame(timeout=0), batch.frames[-1])
        self.assertEqual(client.read_frames(after=1, timeout=0).frames, batch.frames[1:])
        self.assertEqual(client.read_frames(after=0, timeout=0), batch)
        with self.assertRaises(TimeoutError):
            client.read_frames(after=3, timeout=0)

    def test_buffer_reports_eviction_for_each_reader(self):
        client = self.make_client(frame_buffer_capacity=2)
        client.start()
        for number in range(1, 5):
            self.sdk.new_frame_with_data_listener(payload(number))
        lagging = client.read_frames(after=0, timeout=0)
        self.assertEqual([frame.sequence for frame in lagging.frames], [3, 4])
        self.assertEqual(lagging.missed_frames, 2)
        self.assertEqual(client.read_frames(after=2, timeout=0).missed_frames, 0)
        caught_up = client.read_frames(after=3, timeout=0)
        self.assertEqual([frame.sequence for frame in caught_up.frames], [4])
        self.assertEqual(caught_up.missed_frames, 0)

    def test_default_buffer_retains_only_latest_frame(self):
        client = self.make_client()
        client.start()
        self.sdk.new_frame_with_data_listener(payload(1))
        self.sdk.new_frame_with_data_listener(payload(2))
        batch = client.read_frames(after=0, timeout=0)
        self.assertEqual(batch.frames, (client.latest_frame(),))
        self.assertEqual(batch.missed_frames, 1)

    def test_buffered_read_validation(self):
        for capacity in (0, -1, 1.5, True):
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                self.make_client(frame_buffer_capacity=capacity)
        client = self.make_client(frame_buffer_capacity=2)
        with self.assertRaises(RuntimeError):
            client.read_frames(after=0, timeout=0)
        client.start()
        for after in (-1, 0.5, True):
            with self.subTest(after=after), self.assertRaises(ValueError):
                client.read_frames(after=after, timeout=0)
        with self.assertRaises(ValueError):
            client.read_frames(after=0, timeout=float("nan"))
        with self.assertRaises(TimeoutError):
            client.read_frames(after=0, timeout=0)

    def test_buffered_reader_unblocks_on_close(self):
        client = self.make_client(frame_buffer_capacity=2)
        client.start()
        entered = Event()
        errors = []

        def read():
            entered.set()
            try:
                client.read_frames(after=0, timeout=3)
            except RuntimeError as error:
                errors.append(error)

        worker = Thread(target=read, daemon=True)
        worker.start()
        self.assertTrue(entered.wait(1))
        client.close()
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors), 1)
        with self.assertRaises(RuntimeError):
            client.read_frames(after=0, timeout=0)
