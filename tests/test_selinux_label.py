import unittest

from orion_video.selinux_label import LabelError, parse_private_categories


class TestLabels(unittest.TestCase):
    def test_explicit_and_compact_pairs_with_one_kernel_nul(self):
        for suffix in ("c4,c5", "c4.c5", "c5,c4"):
            with self.subTest(suffix=suffix):
                self.assertEqual(
                    parse_private_categories(f"system_u:system_r:container_t:s0:{suffix}\x00\n",
                                             "container_t"), {4, 5},
                )

    def test_only_exact_private_context_is_accepted(self):
        head = "system_u:system_r:container_t:s0:"
        for bad in (
            "",
            head + "c1.c4",
            head + "c1,c1",
            head + "c1,c2,c3",
            head + "c2,c1024",
            head + "c1,c2\x00\x00",
            head + "c1,\x00c2",
            "system_u:system_r:spc_t:s0:c1,c2",
        ):
            with self.subTest(bad=bad), self.assertRaises(LabelError):
                parse_private_categories(bad, "container_t")
