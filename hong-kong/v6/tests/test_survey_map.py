"""The missing-station map is a derivative of the first accepted batch only."""

import base64
import unittest

import numpy as np

from blind_room import station_replies
from city_map import arrays


class SurveyMap(unittest.TestCase):
    def test_survey_only(self):
        for site in (-5, -4, -2, 0, 11, 9933):
            row = {"site": site, "valid": True, "observedStations": [0, 1]}
            self.assertIsNone(station_replies(row, 20))
        # An old full trace without station IDs is not an all-offline trace.
        self.assertIsNone(station_replies({"site": -1, "valid": True}, 20))

    def test_bit_order_empty_and_unused_bits(self):
        self.assertEqual(
            base64.b64decode(station_replies({"site": -1, "valid": False}, 17)), bytes(3)
        )
        row = {"site": -1, "valid": True, "observedStations": [0, 5, 7, 8, 16]}
        self.assertEqual(base64.b64decode(station_replies(row, 17)), bytes([161, 1, 1]))
        noisy = dict(row, result={"confidence": 0.86, "evidence": []}, noisePct=200, level=75)
        self.assertEqual(station_replies(row, 17), station_replies(noisy, 17))

    def test_territory_partitions(self):
        for mode, links in [("supply", 62709), ("drain", 135248)]:
            pairs = arrays(mode + "_survey")["pairs"]
            n = len(pairs)
            self.assertEqual(n, (links + 1) // 2)
            self.assertEqual(pairs.shape, (n, 2))
            self.assertTrue(np.array_equal(np.sort(pairs[pairs >= 0]), np.arange(links)))
            self.assertTrue((pairs[:, 0] >= 0).all())
            if links % 2:
                self.assertEqual(pairs[-1, 1], -1)
            for pct in (0, 1, 37, 99, 100):
                rng = np.random.default_rng(48173)
                present = np.sort(rng.permutation(n)[: int(n * pct / 100 + 0.5)])
                row = {
                    "site": -1,
                    "valid": bool(len(present)),
                    "observedStations": present.tolist(),
                }
                raw = base64.b64decode(station_replies(row, n))
                bits = np.unpackbits(np.frombuffer(raw, dtype=np.uint8), bitorder="little")
                self.assertTrue(np.array_equal(np.flatnonzero(bits), present))
                unknown = pairs[bits[:n] == 0]
                self.assertEqual(
                    int((unknown >= 0).sum()) + int((pairs[present] >= 0).sum()), links
                )
