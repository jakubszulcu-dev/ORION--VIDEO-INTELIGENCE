import io
import unittest

from orion_video.frame_packets import index_packets
from orion_video.oci_output import WorkerOutputError

_BOUNDARY = b"--orion-frame\r\n"
_PACKET = b"\xff\xd8synthetic bytes\xff\xd9"


def packet(data=_PACKET, *, length=None):
    size = len(data) if length is None else length
    return (b"Content-type: image/jpeg\r\nContent-length: " + str(size).encode() + b"\r\n\r\n"
            + data + b"\r\n" + _BOUNDARY)


class TestFramePackets(unittest.TestCase):
    def index(self, body, *, frames=4, packet_limit=128, total=512):
        return index_packets(
            io.BytesIO(body), frame_limit=frames, packet_limit=packet_limit, byte_limit=total,
        )

    def test_valid_generated_packets_give_exact_spans(self):
        second = b"\xff\xd8next\xff\xd9"
        body = _BOUNDARY + packet() + packet(second)
        spans = self.index(body)
        self.assertEqual([body[p.offset:p.offset + p.length] for p in spans], [_PACKET, second])

    def test_packet_delimiter_bytes_inside_payload_are_not_scanned(self):
        data = b"\xff\xd8" + _BOUNDARY + b"\xff\xd9"
        body = _BOUNDARY + packet(data)
        span, = self.index(body)
        self.assertEqual(body[span.offset:span.offset + span.length], data)

    def test_invalid_second_packet_yields_no_spans(self):
        good = _BOUNDARY + packet()
        for bad in (packet(length=9999), packet()[:-4], packet(b"not jpeg"), b"foreign trailer"):
            with self.subTest(bad=bad), self.assertRaises(WorkerOutputError):
                self.index(good + bad)

    def test_missing_initial_boundary_and_forged_lengths_fail_closed(self):
        for bad in (
            packet(),
            _BOUNDARY,
            _BOUNDARY + packet(length=-1),
            _BOUNDARY + packet(length="12345678901234567890123"),
            _BOUNDARY + packet().replace(b"image/jpeg", b"text/html"),
            _BOUNDARY + packet().replace(b"Content-length:", b"Other-header:"),
        ):
            with self.subTest(bad=bad), self.assertRaises(WorkerOutputError):
                self.index(bad)

    def test_independent_frame_packet_and_total_ceilings(self):
        body = _BOUNDARY + packet() + packet()
        for limits in ({"frames": 1}, {"packet_limit": 8}, {"total": len(body) - 1}):
            with self.subTest(limits=limits), self.assertRaises(WorkerOutputError):
                self.index(body, **limits)


if __name__ == "__main__":
    unittest.main()
