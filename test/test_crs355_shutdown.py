import unittest

from meerk40t.balormk.crs355_frame import trace
from meerk40t.balormk.crs355_shutdown import require_off, shutdown
from meerk40t.balormk.crs355_stream import stream


class TestShutdown(unittest.TestCase):
    def test_failures_reported_after_all_commands(self):
        sent = []
        events = []

        def send(*words):
            sent.append(words)
            if words[0] in (31, 14):
                raise IOError("reply lost")

        def event(name, **fields):
            self.assertEqual(sent, [(31,), (2,), (14,), (33, 0)])
            events.append((name, fields))

        with self.assertRaisesRegex(RuntimeError, "unconfirmed"):
            shutdown(send, marking=True, event=event)
        self.assertEqual(len(events[0][1]["errors"]), 2)
        self.assertEqual([fields["command"] for _, fields in events[1:]], [31, 14])

    def test_setup_aborts_before_motion_on_disable_failure(self):
        sent = []

        def send(op, *args, **kwargs):
            sent.append(op)
            if len(sent) == 2:
                raise IOError("disable failed")

        with self.assertRaises(IOError):
            trace(send, [(1, 1)], 1, correction=[(0, 0)])
        self.assertEqual(sent, [31, 2, 31, 2, 14])

    def test_upload_failure_keeps_frame_gpio_free(self):
        sent = []

        def send(op, *args, **kwargs):
            sent.append(op)
            if op == 16:
                raise IOError("upload failed")

        with self.assertRaises(IOError):
            trace(send, [(1, 1)], 1, correction=[(0, 0)])
        self.assertEqual(sent, [31, 2, 14, 21, 16, 31, 2, 14])

    def test_expired_job_uses_separate_shutdown_transport(self):
        sent = []

        def expired(*words):
            raise TimeoutError("job deadline")

        with self.assertRaises(TimeoutError):
            stream([bytes(3072)], expired, len, lambda *a, **kw: None,
                   shutdown_command=lambda *words: sent.append(words))
        self.assertEqual(sent, [(31,), (2,), (14,), (33, 0)])

    def test_failed_preflight_does_not_continue(self):
        sent = []

        def send(op):
            sent.append(op)
            raise IOError("lost reply")

        with self.assertRaises(IOError):
            require_off(send)
        self.assertEqual(sent, [31])

    def test_upload_time_does_not_consume_trace_duration(self):
        now = [0]
        sent = []

        def send(op, *args, **kwargs):
            sent.append(op)
            if op == 16:
                now[0] += 3
            if op == 13:
                now[0] += 1

        trace(send, [(1, 1)], 1, clock=lambda: now[0], sleep=lambda _: None,
              correction=[(0, 0)])
        self.assertEqual(sent.count(13), 1)
        self.assertEqual(sent[-3:], [31, 2, 14])
