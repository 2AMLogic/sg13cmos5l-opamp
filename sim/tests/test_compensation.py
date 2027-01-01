"""Grid coverage, refusals and limit arithmetic of the compensation bench (issue #6).

    cd sim && python3 -m unittest discover -s tests
"""

import math
import sys
import unittest
from pathlib import Path
from unittest import mock

COMPENSATION = Path(__file__).resolve().parents[1] / "compensation"


def load():
    with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", sys.path.copy()):
        sys.modules.pop("bench", None)
        sys.modules.pop("run", None)
        sys.path.insert(0, str(COMPENSATION))
        import run
    return run


RUN = load()
BENCH = RUN.bench


def ac(pm_deg=70.0, ugf=1e7, **over):
    m = {"a0_db": 80.0, "gbw_100k": 9e6, "ugf": ugf, "ugf_last": ugf,
         "ph_ugf": math.radians(pm_deg - 180), "c_ref": 2e-12, "r_ref": 7e3}
    for d in BENCH.DEVICES:
        m.update({f"vds_{d}": 0.3, f"vdss_{d}": 0.1, f"ids_{d}": 1e-5})
    return {**m, **over}


FOLLOWER = {"phase_margin_deg": 68, "unity_crossing_hz": 9e6, "unity_crossing_count": 1}
SLEW = {"t_rise": 30e-9, "t_fall": 25e-9, "t_rise_in": 15e-9, "t_fall_in": 12.5e-9}
STEP = {"v_lo0": -0.05, "v_hi": 0.05, "v_lo1": -0.05, "v_max": 0.052, "v_min": -0.051,
        "t_out_rise": 0.25e-6, "t_out_fall": 1.76e-6, "v_hi_early": 0.05, "v_lo1_early": -0.05}


def parsed(ac_by_key=None, drop=()):
    """Every point good, except ``drop`` = {(kind, key): reason}."""
    out = {}
    for kind, values in (("ac", None), ("follower", FOLLOWER), ("slew", SLEW), ("step", STEP)):
        good = {k: (values or (ac_by_key or {}).get(k) or ac()) for k in BENCH.keys()
                if (kind, k) not in drop}
        out[kind] = {"good": good, "bad": {k: r for (kd, k), r in dict(drop).items() if kd == kind}}
    return out


class Decks(unittest.TestCase):
    def test_generated_decks_are_current_and_sweep_the_capacitor(self):
        for kind, lines in BENCH.decks().items():
            self.assertEqual((BENCH.TB / f"{kind}.spice").read_text(), "\n".join(lines) + "\n")
            dut = [line for line in lines if line.startswith("XCc ")]
            self.assertEqual(len(dut), 1)
            self.assertIn("m={ccscale}", dut[0].split())
            self.assertIn(".param ccscale=1", lines)
            # The amplifier's vss port is ground in every deck.
            self.assertEqual([line.split()[2] for line in lines if line.startswith("Xdut ")], ["0"])

    def test_the_netlist_has_the_chosen_devices_with_the_body_on_vss(self):
        cc, rz = BENCH.compensation()
        self.assertEqual((cc[3], cc[2]), ("cap_cmomi", "out"))
        self.assertEqual((rz[3], rz[4]), ("vss", "rppd"))

    def test_an_untied_body_or_an_ideal_device_is_refused(self):
        good = BENCH.cards()
        for old, new in ((" vss rppd", " sub! rppd"), ("cap_cmomi", "cap_cmomf"),
                         ("XRz o1 zc", "XRz f1 zc")):
            bad = [line.replace(old, new) if line.startswith(("XRz", "XCc")) else line
                   for line in good]
            self.assertNotEqual(bad, good)
            with mock.patch.object(BENCH, "cards", return_value=bad):
                with self.assertRaises(SystemExit):
                    BENCH.compensation()
        with mock.patch.object(BENCH, "cards", return_value=[
                "Cc zc out 2.5p m=1" if line.startswith("XCc") else line for line in good]):
            with self.assertRaises(SystemExit):
                BENCH.compensation()

    def test_each_request_is_the_405_point_grid_with_the_capacitor_library_first(self):
        self.assertEqual(len(BENCH.keys()), 405)
        self.assertEqual(len(set(BENCH.keys())), 405)
        for kind in RUN.KINDS:
            req = BENCH.request(kind, f"{kind}.spice", Path("/osdi"))
            c = req["corners"]
            self.assertEqual(len(c["process"]) * len(c["supply_v"]["vdd"])
                             * len(c["temperature_c"]) * len(c["params"]["ccscale"]), 405)
            self.assertEqual({p["name"] for p in c["process"]},
                             {f"{m}_{r}" for m in BENCH.MOS for r in BENCH.RES})
            for p in c["process"]:
                self.assertEqual([s["section"].split("_")[0] for s in p["sections"]],
                                 ["cap", "mos", "res"])
            self.assertEqual(c["params"]["ccscale"], [0.8, 1.0, 1.2])
            names = [m["name"] for m in req["measurements"]]
            self.assertEqual(len(names), len(set(names)))

    def test_step_sample_indices_are_on_the_grid(self):
        self.assertEqual(BENCH.index(BENCH.STEP_T1), 400)
        with self.assertRaises(SystemExit):
            BENCH.index(0.25e-9)

    def test_follower_load_and_injection_polarities(self):
        ac, follower = (BENCH.decks()[k] for k in ("ac", "follower"))
        self.assertIn("Lfb out inn 1g", ac)
        self.assertIn("Cfb inn 0 1", ac)
        self.assertIn("CL out 0 2e-12", follower)
        self.assertIn("Xdut vdd 0 inn mid out ib opamp_fc", follower)
        self.assertIn("Vinj out inn dc 0 ac 1", follower)
        self.assertIn("Iinj 0 inn dc 0 ac 0", follower)
        self.assertFalse(any(line.startswith(("Lfb", "Cfb")) for line in follower))
        req = BENCH.request("follower", "follower.spice", Path("/osdi"))
        passes = {p["name"]: {a["target"]: a["value"] for a in p["alter"]}
                  for p in req["analysis"]["passes"]}
        for m in req["measurements"]:
            t = m["tian"]
            self.assertEqual(t["series_injection"], {"load_node": "inn", "source": "vinj"})
            self.assertEqual(passes[t["voltage_pass"]], {"Vinj": 1, "Iinj": 0})
            self.assertEqual(passes[t["current_pass"]], {"Vinj": 0, "Iinj": 1})


class TieCheck(unittest.TestCase):
    LISTING = ("   130 : n.xdut.xcc.ncap xdut.zc out 0 xdut.xcc:cap_cmomi_mod w=1\n"
               "   876 : n.xdut.xrz.nr1 xdut.o1 {} xdut.zc xdut.xrz.dt xdut.xrz:res_rppd l=1\n"
               "   877 : .model xdut.xrz:res_rppd r3_cmc rsh=260\n"
               "   880 : n.xrref.nr1 rra 0 0 xrref.dt xrref:res_rppd l=1\n")

    def test_the_body_is_the_second_terminal_of_the_amplifiers_resistor(self):
        self.assertEqual(RUN.body_node(self.LISTING.format("0")), "0")
        self.assertEqual(RUN.body_node(self.LISTING.format("xdut.sub!")), "xdut.sub!")
        with self.assertRaises(SystemExit):
            RUN.body_node("1 : n.xrref.nr1 rra 0 0 xrref.dt m\n")

    def test_only_top_level_sources_to_ground_drive_a_node(self):
        deck = [".subckt a p", "Vx inside 0 1", ".ends", "Vdd vdd 0 1", "Vin inp mid 0",
                "Emid mid 0 vdd 0 0.5", "Vsub sub! 0 0"]
        self.assertEqual(RUN.driven_nodes(deck), {"0", "vdd", "mid", "sub!"})

    def test_a_floating_body_and_a_passing_control_are_both_refused(self):
        for nodes in (("xdut.sub!", "xdut.sub!"), ("0", "0")):
            with mock.patch.object(RUN, "flattened_body", side_effect=nodes):
                with self.assertRaises(SystemExit):
                    RUN.tie_check(None, Path("."))
        with mock.patch.object(RUN, "flattened_body", side_effect=("0", "xdut.sub!")):
            self.assertEqual(RUN.tie_check(None, Path("."))["body_node"], "0")


class Results(unittest.TestCase):
    KEY = ("ss", "bcs", 1.08, 125.0, 0.8)

    def corner(self, status="pass", **over):
        names = ["t_rise", "t_fall", "t_rise_in", "t_fall_in"]
        c = {"process": "ss_bcs", "supply_v": {"vdd": 1.08}, "temperature_c": 125,
             "params": {"ccscale": 0.8}, "status": status,
             "measurements": [{"name": n, "value": SLEW[n], "status": "pass"} for n in names]}
        return {**c, **over}, names

    def test_a_point_that_failed_or_is_missing_is_kept_as_a_failure(self):
        c, names = self.corner()
        out = RUN.parse({"corners": [c]}, names)
        self.assertEqual(out["good"][self.KEY], SLEW)
        self.assertEqual(len(out["bad"]), 404)
        for broken in (self.corner(status="error")[0],
                       self.corner(measurements=c["measurements"][:3])[0],
                       self.corner(measurements=[{**c["measurements"][0], "value": None},
                                                 *c["measurements"][1:]])[0]):
            out = RUN.parse({"corners": [broken]}, names)
            self.assertNotIn(self.KEY, out["good"])
            self.assertEqual(len(out["bad"]), 405)

    def test_an_unrequested_or_repeated_point_is_refused(self):
        c, names = self.corner()
        for corners in ([c, c], [self.corner(temperature_c=85)[0]],
                        [self.corner(params={"ccscale": 0.9})[0]]):
            with self.assertRaises(SystemExit):
                RUN.parse({"corners": corners}, names)

    def test_a_capacity_refusal_is_recognised_on_either_stream(self):
        # klt sim exits 1 with an empty stdout and the error envelope on stderr.
        stderr = 'klt sim: launch refused\n{\n "error": {\n  "code": "batch_no_capacity"\n }\n}\n'
        envelope, code = RUN.read_reply("", stderr)
        self.assertEqual(code, "batch_no_capacity")
        self.assertEqual(RUN.parse(envelope, ["t_rise"])["good"], {})
        self.assertEqual(RUN.read_reply('{"error": {"code": "batch_no_capacity"}}', "")[1],
                         "batch_no_capacity")
        self.assertEqual(RUN.read_reply("", "Traceback: boom"), (None, ""))
        report = {"status": "pass", "corners": [{}]}
        self.assertEqual(RUN.read_reply(__import__("json").dumps(report), ""), (report, ""))

    def test_derived_quantities(self):
        a = RUN.derive_ac(ac(pm_deg=64.25))
        self.assertAlmostEqual(a["pm"], 64.25)
        self.assertAlmostEqual(a["idd"], 10 + 10 * len(BENCH.FROM_VDD))
        self.assertAlmostEqual(a["margins"]["m9"], 200.0)
        s = RUN.derive_slew(SLEW)
        self.assertAlmostEqual(s["sr_rise"], 10.0)
        self.assertAlmostEqual(s["sr"], 10.0)
        self.assertAlmostEqual(s["sr_inner"], 0.0)
        t = RUN.derive_step(STEP)
        self.assertAlmostEqual(t["os_rise"], 0.02)
        self.assertAlmostEqual(t["os_fall"], 0.01)
        self.assertAlmostEqual(t["ts_rise"], 50.5e-9)
        self.assertAlmostEqual(t["ts_fall"], 60.5e-9)

    def test_limits_compare_before_rounding_and_failures_are_counted(self):
        low = {self.KEY: ac(pm_deg=64.999)}
        s = RUN.summary(RUN.rows_of(parsed(low)))
        self.assertFalse(s["checks"]["pm"]["met"])
        self.assertEqual([r["key"] for r in s["checks"]["pm"]["misses"]], [self.KEY])
        self.assertTrue(s["checks"]["a0"]["met"])
        self.assertTrue(RUN.summary(RUN.rows_of(parsed()))["checks"]["pm"]["met"])
        # A point with no AC result cannot leave the phase margin "met".
        s = RUN.summary(RUN.rows_of(parsed(drop={("ac", self.KEY): "status error"})))
        self.assertEqual(s["failed"], 1)
        self.assertFalse(s["checks"]["pm"]["met"])
        self.assertTrue(s["checks"]["sr"]["met"])

    def test_a_second_crossing_or_an_unsettled_step_fails_the_point(self):
        rows = RUN.rows_of(parsed({self.KEY: ac(ugf_last=5e8)}))
        self.assertEqual(sum(bool(r["failed"]) for r in rows), 1)
        drifting = {**STEP, "v_hi_early": 0.0495}
        p = parsed()
        p["step"]["good"][self.KEY] = drifting
        self.assertEqual(sum(bool(r["failed"]) for r in RUN.rows_of(p)), 1)

    def test_follower_is_checked_independently_before_rounding(self):
        for change in ({"phase_margin_deg": 64.999}, {"unity_crossing_count": 2}):
            p = parsed()
            p["follower"]["good"][self.KEY] = {**FOLLOWER, **change}
            checks = RUN.summary(RUN.rows_of(p))["checks"]
            self.assertTrue(checks["pm"]["met"])
            self.assertFalse(checks["follower_pm"]["met"])
            self.assertEqual([r["key"] for r in checks["follower_pm"]["misses"]], [self.KEY])
        s = RUN.summary(RUN.rows_of(parsed(drop={("follower", self.KEY): "missing"})))
        self.assertEqual(s["failed"], 1)
        self.assertFalse(s["checks"]["follower_pm"]["met"])

    def test_step_rows_are_the_worst_margin_of_the_grid_and_of_each_resistor_corner(self):
        worst = {("tt", "typ", 1.2, 27.0, 1.0): ac(pm_deg=66), self.KEY: ac(pm_deg=61),
                 ("ff", "wcs", 1.32, -40.0, 1.2): ac(pm_deg=67)}
        picked = RUN.step_points(RUN.rows_of(parsed(worst)))
        self.assertEqual([r["key"] for _, r in picked],
                         [self.KEY, ("tt", "typ", 1.2, 27.0, 1.0), self.KEY,
                          ("ff", "wcs", 1.32, -40.0, 1.2)])
        over = {**STEP, "v_max": 0.0611}
        self.assertFalse(RUN.step_ok(RUN.derive_step(over)))
        self.assertFalse(RUN.step_ok(RUN.derive_step({**STEP, "t_out_rise": 0.75e-6})))
        self.assertTrue(RUN.step_ok(RUN.derive_step(STEP)))

    def test_the_record_reports_misses_and_failed_points(self):
        p = parsed({self.KEY: ac(pm_deg=61)}, drop={("slew", ("tt", "typ", 1.2, 27.0, 1.0)): "status error"})
        tie = {"body_node": "0", "control_body_node": "xdut.sub!"}
        pdk = mock.Mock(revision="f7b")
        with mock.patch.object(RUN, "sha", return_value="0" * 64):
            headers = {k: {} for k in RUN.KINDS}
            headers["step"] = {"environment": {"batch_reuse": {"reused": True}}}
            text = "\n".join(RUN.record("id", RUN.rows_of(p), tie, headers,
                                        pdk, "abc", Path(".")))
        self.assertEqual(text.count("Reused a previously completed job"), 1)
        self.assertIn("| 61.00 | 68.00 | +7.00 |", text)
        self.assertIn("**1 point(s) failed to produce a result", text)
        self.assertIn("| Phase margin | ≥ 65° (draft 60° + 5° reserve, DR-0005) | 61.00 °", text)
        self.assertIn("**UNMET**", text)
        self.assertIn("| tt | typ | 27 | 1.20 | 1.00 | **FAILED**: slew: status error", text)
        self.assertIn("## Points below the phase margin limit", text)


class Recorded(unittest.TestCase):
    """The figures DR-0005 quotes, recomputed from the stored measurements."""

    ID = "20270101-195137-550b414"

    @classmethod
    def setUpClass(cls):
        cls.rows = RUN.rows_of(RUN.load(cls.ID))
        cls.summary = RUN.summary(cls.rows)

    def worst(self, key):
        c = self.summary["checks"][key]
        return round(c["worst"][key], 2), c["worst"]["key"], len(c["misses"]), c["met"]

    def test_all_405_points_have_every_result(self):
        self.assertEqual(len(self.rows), 405)
        self.assertEqual(self.summary["failed"], 0)
        self.assertEqual({r["key"] for r in self.rows}, set(BENCH.keys()))

    def test_worst_points_and_verdicts(self):
        self.assertEqual(self.worst("pm"), (70.0, ("ss", "bcs", 1.08, 125.0, 0.8), 0, True))
        self.assertEqual(self.worst("a0"), (79.78, ("ff", "typ", 1.08, 125.0, 1.2), 0, True))
        self.assertEqual(self.worst("gbw")[0::2], (8.53, 0))
        self.assertEqual(self.worst("ugf")[0::2], (8.4, 0))
        self.assertEqual(self.worst("sr"), (4.72, ("ss", "wcs", 1.08, -40.0, 1.2), 318, False))
        # The margin over the target, before rounding.
        low = min(r["pm"] for r in self.rows)
        self.assertGreaterEqual(low, RUN.PM_TARGET_DEG)
        self.assertAlmostEqual(low - RUN.PM_TARGET_DEG, 5.00, places=2)

    def test_slew_misses_by_capacitor_scale_and_edge(self):
        by_scale = {s: sum(r["sr"] < RUN.DRAFT_SLEW_V_US for r in self.rows if r["scale"] == s)
                    for s in BENCH.SCALES}
        self.assertEqual(by_scale, {0.8: 48, 1.0: 135, 1.2: 135})
        self.assertTrue(all(r["sr_rise"] < r["sr_fall"] for r in self.rows))
        self.assertAlmostEqual(max(r["sr"] for r in self.rows), 8.34, places=2)
        self.assertAlmostEqual(min(r["sr"] for r in self.rows if r["scale"] == 0.8), 6.87, places=2)

    def test_slew_follows_the_tail_current_into_the_capacitor(self):
        ac = RUN.load(self.ID)["ac"]["good"]
        tail = {r["key"]: 1e6 * abs(ac[r["key"]]["ids_m5"]) for r in self.rows}
        rise = [r["sr_rise"] * r["c"] / tail[r["key"]] for r in self.rows]
        fall = [r["sr_fall"] * r["c"] / tail[r["key"]] for r in self.rows]
        self.assertEqual((round(min(rise), 2), round(max(rise), 2)), (0.77, 0.94))
        self.assertEqual((round(min(fall), 2), round(max(fall), 2)), (0.89, 1.02))
        self.assertEqual((round(min(tail.values()), 1), round(max(tail.values()), 1)), (18.5, 23.2))
        by = {r["key"]: r for r in self.rows}
        growth = [by[k[:4] + (0.8,)]["sr_rise"] / by[k[:4] + (1.2,)]["sr_rise"]
                  for k in by if k[4] == 1.0]
        # 1.50 if the capacitor alone is charged, 1.27 if the load is too.
        self.assertEqual((round(min(growth), 2), round(max(growth), 2)), (1.41, 1.46))
        worst = min(self.rows, key=lambda r: r["sr"])
        m = ac[worst["key"]]
        self.assertAlmostEqual(1e6 * abs(m["ids_m10"]) / (1e12 * BENCH.CL + worst["c"]), 7.04, places=2)
        self.assertAlmostEqual(tail[worst["key"]] / worst["c"], 5.32, places=2)

    def test_one_operating_point_scatters_with_solver_tolerance(self):
        groups = {}
        for r in self.rows:
            groups.setdefault(r["key"][0:1] + r["key"][2:4], []).append(r["margins"])
        spread = sorted(max(max(m[d] for m in g) - min(m[d] for m in g) for d in g[0])
                        for g in groups.values())
        self.assertEqual(len(spread), 45)
        self.assertAlmostEqual(spread[-1], 0.186, places=3)
        self.assertLess(spread[-2], 0.0045)

    def test_binding_corners_and_the_cold_crossing(self):
        def low(res, scale):
            r = min((r for r in self.rows if r["res"] == res and r["scale"] == scale),
                    key=lambda r: r["pm"])
            return round(r["pm"], 2), r["key"][0], r["key"][3]
        self.assertEqual(low("bcs", 0.8), (70.0, "ss", 125.0))
        self.assertEqual(low("wcs", 0.8), (70.59, "ff", -40.0))
        self.assertEqual(low("typ", 0.8), (76.22, "ss", 125.0))
        self.assertAlmostEqual(max(r["ugf"] for r in self.rows), 57.20, places=2)
        self.assertAlmostEqual(max(r["pm"] for r in self.rows), 101.02, places=2)

    def test_step_limits_at_every_point(self):
        self.assertTrue(all(RUN.step_ok(r) for r in self.rows))
        worst = max(self.rows, key=lambda r: max(r["os_rise"], r["os_fall"]))
        self.assertEqual(worst["key"], ("ss", "bcs", 1.08, 125.0, 0.8))
        self.assertAlmostEqual(100 * worst["os_rise"], 8.12, places=2)
        self.assertAlmostEqual(1e9 * max(max(r["ts_rise"], r["ts_fall"]) for r in self.rows), 112.5)
        self.assertEqual([r["key"] for _, r in RUN.step_points(self.rows)],
                         [("ss", "bcs", 1.08, 125.0, 0.8), ("ss", "typ", 1.08, 125.0, 0.8),
                          ("ss", "bcs", 1.08, 125.0, 0.8), ("ff", "wcs", 1.32, -40.0, 0.8)])

    def test_the_simulated_capacitor_and_resistor_follow_their_axes(self):
        c = {s: {round(r["c"], 4) for r in self.rows if r["scale"] == s} for s in BENCH.SCALES}
        self.assertEqual(c, {0.8: {2.3128}, 1.0: {2.891}, 1.2: {3.4692}})
        r27 = {res: {round(r["r"]) for r in self.rows if r["res"] == res and r["temp"] == 27.0}
               for res in BENCH.RES}
        self.assertEqual(r27, {"typ": {7048}, "bcs": {6168}, "wcs": {7982}})

    def test_dr0004_operating_points_and_gain_still_hold(self):
        import gzip
        import json
        import math
        dm, di = RUN.dr0004_delta(self.rows)
        # Not zero, and not a circuit change: DR-0004's deck solves nine
        # amplifiers at ngspice's default tolerance, and its own figures move
        # by this much when the tolerance is tightened (DR-0005).
        self.assertAlmostEqual(dm, 0.2852, places=4)
        self.assertLess(di, 1e-4)
        old = json.loads(gzip.decompress(RUN.DR0004.read_bytes()))
        gain = max(abs(r["a0"] - 20 * math.log10(abs(complex(
            old[f"{r['mos']}@{r['temp']:g}"][f"re_{RUN.DR0004_SUPPLY[r['vdd']]}_010"],
            old[f"{r['mos']}@{r['temp']:g}"][f"im_{RUN.DR0004_SUPPLY[r['vdd']]}_010"]))))
            for r in self.rows)
        self.assertLess(gain, 0.011)
        stacks = {d: round(min(r["margins"][d] for r in self.rows), 2)
                  for d in ("m7", "m7c", "m8", "m8c")}
        # DR-0004 recorded M8 +21.05 and M8C +22.41 from its own deck.
        self.assertEqual(stacks, {"m7": 21.42, "m7c": 29.89, "m8": 21.04, "m8c": 22.15})
        self.assertTrue(all(v >= 10 for v in stacks.values()))
        self.assertAlmostEqual(min(min(r["margins"].values()) for r in self.rows), 17.45, places=2)
        self.assertAlmostEqual(min(r["idd"] for r in self.rows), 95.53, places=2)
        self.assertAlmostEqual(max(r["idd"] for r in self.rows), 114.30, places=2)

    def test_the_tie_check_of_the_run_and_its_control(self):
        import json
        tie = json.loads((COMPENSATION / "corners" / self.ID / "tie-check.json").read_text())
        self.assertEqual(tie, {"body_node": "0", "driven": True,
                               "control_body_node": "xdut.sub!", "control_driven": False})


if __name__ == "__main__":
    unittest.main()
