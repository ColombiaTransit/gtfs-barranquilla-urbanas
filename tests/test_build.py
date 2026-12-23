import csv
import math
import sys
import unittest
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_gtfs as b


def dist(a, c):
    return math.hypot((a[0] - c[0]) * 110620, (a[1] - c[1]) * 109345)


class FeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = b.build(date(2026, 12, 23))
        cls.stops = {s["stop_id"]: (float(s["stop_lat"]), float(s["stop_lon"])) for s in cls.t["stops"]}
        cls.source = {r["stop_id"]: r["source"] for r in b.read("stops")}
        cls.lines, cls.patterns, cls.rows = defaultdict(list), defaultdict(list), defaultdict(list)
        for p in cls.t["shapes"]:
            cls.lines[p["shape_id"]].append((float(p["shape_dist_traveled"]), float(p["shape_pt_lat"]), float(p["shape_pt_lon"])))
        for r in b.read("patterns"):
            cls.patterns[r["pattern_id"]].append((r["stop_id"], float(r["shape_dist_traveled"])))
            cls.rows[r["pattern_id"]].append(r)

    def test_all_routes_of_the_amb(self):
        with (ROOT / "research/amb_route_maps/manifest.csv").open(encoding="utf-8", newline="") as f:
            maps = {r["route_label"] for r in csv.DictReader(f)}
        self.assertEqual({r["amb_code"] for r in b.read("routes")}, maps | {"PT2-4102 B"})
        self.assertEqual(len({r["route_short_name"] for r in self.t["routes"]}), 94)
        self.assertEqual({s["stop_id"] for s in self.t["stop_times"]}, set(self.stops))

    def test_headways_follow_the_register(self):
        with (ROOT / "research/route_service.csv").open(encoding="utf-8", newline="") as f:
            register = {r["route_short_name"]: r for r in csv.DictReader(f)}
        renamed = {"C5-4135": "C5-4136", "C2-B-4187": "C2-B-4188", "PT2-4102": "PT2-4102-A", "PT2-4102 B": "PT2-4102-B",
                   "PT3-4103": "PT3-4103-A", "PT4-4104": "PT4-4104-A", "PT5-4105": "PT5-4105-A"}
        for r in b.read("routes"):
            row = register[renamed.get(r["amb_code"], r["amb_code"])]
            used = {int(f["headway_secs"]) for f in self.t["frequencies"] if f["trip_id"] == r["route_id"] + "-weekday"}
            share = 2 if r["route_id"] == "PT1" else 1  # Two variants share the buses
            self.assertEqual(used, {share * int(row["peak_headway_secs"]), share * int(row["offpeak_headway_secs"])}, r["route_id"])

    def test_hours_follow_the_companies(self):
        hours = {}
        for f in self.t["frequencies"]:
            pid, day = f["trip_id"].rsplit("-", 1)
            first, last = hours.get((pid, day), ("99", ""))
            hours[pid, day] = min(first, f["start_time"][:5]), max(last, f["end_time"][:5])
        with (ROOT / "research/company_hours.csv").open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                for pid in {"A1": ("A1A", "A1B"), "PT2": ("PT2", "PT2B")}.get(r["route"], (r["route"],)):
                    self.assertEqual(hours[pid, r["service_id"]], (r["first"], r["last"]), (pid, r["service_id"]))
        for (pid, day), (_, last) in hours.items():
            self.assertGreaterEqual(last, "17:30" if day == "sunday" else "19:00", (pid, day))

    def beside(self, pid):
        line, i = self.lines[pid], 1
        for sid, s in self.patterns[pid]:
            while i < len(line) - 1 and line[i][0] < s:
                i += 1
            p, q, x = line[i - 1], line[i], self.stops[sid]
            f = (s - p[0]) / ((q[0] - p[0]) or 1)
            here = (p[1] + f * (q[1] - p[1]), p[2] + f * (q[2] - p[2]))
            cross = (q[2] - p[2]) * (x[0] - p[1]) - (q[1] - p[1]) * (x[1] - p[2])
            yield sid, dist(here, x), cross < 0

    def test_stops_lie_beside_their_line(self):
        for pid in self.patterns:
            for sid, away, _ in list(self.beside(pid))[1:-1]:
                # The maps of routes in the same wide street are up to 35 metres apart.
                self.assertLess(away, 40, (pid, sid))

    def test_estimated_stops_are_on_the_right_hand_side(self):
        side = [right for pid in self.patterns for sid, _, right in self.beside(pid) if self.source[sid] == "estimated"]
        self.assertGreater(sum(side) / len(side), 0.95)

    def test_distances_match_the_line(self):
        for pid, line in self.lines.items():
            for p, q in zip(line, line[1:]):
                self.assertLess(abs(dist(p[1:], q[1:]) - (q[0] - p[0])), 3, pid)
            self.assertEqual(self.patterns[pid][0][1], 0, pid)
            self.assertLess(abs(self.patterns[pid][-1][1] - line[-1][0]), 1, pid)
            for (a, x), (c, y) in zip(self.patterns[pid], self.patterns[pid][1:]):
                self.assertNotEqual(a, c, pid)
                self.assertGreater(y - x, 40, (pid, a, c))
                self.assertLess(y - x, 1100, (pid, a, c))

    def test_every_route_goes_out_and_back(self):
        for pid, stops in self.patterns.items():
            self.assertEqual(stops[0][0], stops[-1][0], pid)
            signs = len(dict.fromkeys(r["headsign"] for r in self.rows[pid]))
            self.assertEqual(signs, 1 if pid in ("PT4", "PT5") else 2, pid)

    def test_known_stops(self):
        share = sum(s in ("siu", "transmetro") for s in self.source.values()) / len(self.source)
        self.assertGreater(share, 0.7)
        # Stops shared with Transmetro have the ID of its feed.
        self.assertGreater(sum(s.startswith("stop_") for s in self.stops), 240)

    def test_public_names(self):
        for s in self.t["stops"]:
            self.assertNotRegex(s["stop_name"], r"(?i)^$|sin nombre|provisional|[ns]-[ns]\b|\s{2}|[.,]$")

    def test_speeds_are_plausible(self):
        for pid, rows in self.rows.items():
            speed = float(rows[-1]["shape_dist_traveled"]) / int(rows[-1]["run_seconds"]) * 3.6
            self.assertTrue(14 < speed < 19, (pid, speed))

    def test_frequencies_and_calendar(self):
        last = {}
        for f in self.t["frequencies"]:
            self.assertLess(f["start_time"], f["end_time"])
            self.assertGreaterEqual(f["start_time"], last.get(f["trip_id"], ""))
            last[f["trip_id"]] = f["end_time"]
        added = {r["date"] for r in self.t["calendar_dates"] if r["exception_type"] == 1}
        self.assertEqual(added, {"20261225", "20270101", "20270111", "20270322"})


if __name__ == "__main__":
    unittest.main()
