"""Grid coverage, refusals and limit arithmetic of the compensation bench (issue #6).

    cd sim && python3 -m unittest discover -s tests
"""

import contextlib
import csv
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

COMPENSATION = Path(__file__).resolve().parents[1] / "compensation"
SIZING_RUN = "20270101-205622-9c720c6"
SLEW_RUN = "20270101-233203-28e14bf"


def load():
    with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", sys.path.copy()):
        sys.modules.pop("bench", None)
        sys.modules.pop("run", None)
        sys.modules.pop("screen", None)
        sys.path.insert(0, str(COMPENSATION))
        import run
        import screen
    return run, screen


RUN, SCREEN = load()
BENCH = RUN.bench


def ac(pm_deg=70.0, ugf=1e7, **over):
    m = {"a0_db": 80.0, "gbw_100k": 9e6, "unity_crossing_hz": ugf,
         "phase_margin_deg": pm_deg, "unity_crossing_count": 1, "c_ref": 2e-12, "r_ref": 7e3}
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
    def test_reanalysis_checks_the_netlist_even_when_generated_decks_match_the_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / "opamp_fc.spice"
            original = BENCH.NETLIST.read_text()
            changed.write_text(original.replace("w=38u l=38u", "w=39u l=39u"))
            self.assertNotEqual(changed.read_text(), original)
            with mock.patch.object(BENCH, "NETLIST", changed), mock.patch.object(RUN, "git", return_value=""):
                with self.assertRaisesRegex(SystemExit, "ac.spice does not match the current netlist"):
                    RUN.reanalyze(SLEW_RUN)

    def test_ac_uses_continuous_transfer_phase_and_counts_both_directions(self):
        req = BENCH.request("ac", "ac.spice", Path("/osdi"))
        transfer = {m["name"]: m["transfer"] for m in req["measurements"] if "transfer" in m}
        self.assertEqual(transfer, {
            key: {"num": "v(out)", "den": "v(inp)", "metric": key}
            for key in ("phase_margin_deg", "unity_crossing_hz", "unity_crossing_count")})
        self.assertEqual({m["name"] for m in req["measurements"]}, set(ac()))
        manifest = json.loads((BENCH.TB / "measurements.json").read_text())
        self.assertEqual(manifest["ac"]["measurements"], req["measurements"])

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

    def test_screen_varies_only_passive_dimensions_and_their_copies(self):
        for kind in ("ac", "follower", "slew"):
            original = BENCH.decks()[kind]
            swept = SCREEN.sized(original)
            self.assertEqual(len(swept), len(original) + 1)
            for before, after in zip(original[1:], swept[2:]):
                if before.startswith(("XCc ", "Xcref ")):
                    self.assertIn("w={side*1u} l={side*1u}", after)
                    self.assertIn("m={ccscale}", after)
                elif before.startswith(("XRz ", "Xrref ")):
                    self.assertIn("w=1u l={rlen*1u}", after)
                else:
                    self.assertEqual(after, before)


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

    def test_screen_requires_each_requested_pair_at_the_specified_point(self):
        points = [self.corner(params={"ccscale": 0.8, "side": side, "rlen": length})[0]
                  for side, length in SCREEN.SIZES]
        with mock.patch.object(RUN, "submit", return_value={"corners": points}) as submit:
            values = SCREEN.measure("slew", SCREEN.HOT, None, Path("."))
            self.assertEqual(set(values), set(SCREEN.SIZES))
            params = submit.call_args.kwargs["corners"]["params"]
            self.assertEqual(list(zip(params["side"], params["rlen"])), SCREEN.SIZES)
            with self.assertRaises(SystemExit):
                SCREEN.measure("slew", SCREEN.SLOW, None, Path("."))
            points.pop()
            with self.assertRaises(SystemExit):
                SCREEN.measure("slew", SCREEN.HOT, None, Path("."))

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
        self.assertEqual(RUN.read_reply(json.dumps(report), ""), (report, ""))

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

    def test_negative_margin_does_not_wrap_to_a_pass(self):
        # ss / res_bcs, 1.08 V, 125 C, ccscale=0.10 (outside the design grid).
        result = RUN.summary(RUN.rows_of(parsed({self.KEY: ac(pm_deg=-3.02027)})))
        self.assertEqual(result["failed"], 0)
        check = result["checks"]["pm"]
        self.assertFalse(check["met"])
        self.assertEqual(check["worst"]["pm"], -3.02027)

    def test_a_fall_followed_by_a_rise_fails_even_with_good_first_margin(self):
        m = ac(pm_deg=95.74, ugf=9949.65, unity_crossing_count=2)
        result = RUN.summary(RUN.rows_of(parsed({self.KEY: m})))
        self.assertEqual(result["failed"], 1)
        check = result["checks"]["pm"]
        self.assertFalse(check["met"])
        self.assertEqual([r["key"] for r in check["misses"]], [self.KEY])
        self.assertTrue(result["checks"]["follower_pm"]["met"])

    def test_zero_slew_time_and_flat_step_are_invalid_results(self):
        p = parsed()
        p["slew"]["good"][self.KEY] = {**SLEW, "t_rise": 0}
        p["step"]["good"][self.KEY] = {**STEP, "v_hi": STEP["v_lo0"]}
        row = next(r for r in RUN.rows_of(p) if r["key"] == self.KEY)
        self.assertEqual(len(row["failed"]), 2)
        self.assertNotIn("sr", row)
        self.assertFalse(RUN.step_ok(row))

    def test_the_slower_edge_is_compared_before_rounding(self):
        for edge in ("t_rise", "t_fall"):
            p = parsed()
            p["slew"]["good"][self.KEY] = {**SLEW, edge: 0.30 / 7.5099e6}
            check = RUN.summary(RUN.rows_of(p))["checks"]["sr"]
            self.assertEqual(round(check["worst"]["sr"], 2), 7.51)
            self.assertFalse(check["met"])
            self.assertEqual([r["key"] for r in check["misses"]], [self.KEY])

    def test_replay_rejects_missing_or_nonfinite_measurements(self):
        for kind, field, metric in (("slew", "t_fall", "sr"), ("slew", "t_rise", "sr"),
                                    ("ac", "phase_margin_deg", "pm"),
                                    ("follower", "phase_margin_deg", "follower_pm")):
            for value in (None, math.nan, math.inf):
                p = parsed()
                m = p[kind]["good"][self.KEY].copy()
                if value is None:
                    del m[field]
                else:
                    m[field] = value
                p[kind]["good"][self.KEY] = m
                result = RUN.summary(RUN.rows_of(p))
                self.assertEqual(result["failed"], 1)
                self.assertFalse(result["checks"][metric]["met"])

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


class Runner(unittest.TestCase):
    """Exercise the command, storage and reporting with synthetic klt replies."""

    KEY = ("ss", "bcs", 1.08, 125.0, 0.8)

    def test_same_second_reanalysis_preserves_an_existing_failure_record(self):
        now = RUN.dt.datetime(2027, 1, 1, 12, 0, 0, tzinfo=RUN.dt.timezone.utc)
        with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(RUN, "HERE", Path(tmp)),
              mock.patch.object(RUN.dt, "datetime") as clock,
              mock.patch.object(RUN, "git", side_effect=lambda cmd, *args: "" if cmd == "status" else "abc"),
              mock.patch.object(RUN, "find_pdk", return_value=mock.Mock(revision="f7b")),
              contextlib.redirect_stdout(io.StringIO())):
            clock.now.return_value = now
            (Path(tmp) / "corners").symlink_to(COMPENSATION / "corners", target_is_directory=True)
            records = Path(tmp) / "records"
            records.mkdir()
            prior = records / "20270101-120000-abc.md"
            prior.write_text("failed point")
            RUN.reanalyze(SLEW_RUN)
            self.assertEqual(prior.read_text(), "failed point")
            self.assertIn(SLEW_RUN, (records / "20270101-120001-abc.md").read_text())

    def run_grid(self, points, *, invalid):
        def submit(kind, pdk, work):
            work.mkdir(parents=True, exist_ok=True)
            deck = f"{kind}.spice"
            (work / deck).write_bytes((BENCH.TB / deck).read_bytes())
            (work / f"{kind}.request.json").write_text("{}")
            corners = [
                {"process": f"{mos}_{res}", "supply_v": {"vdd": vdd}, "temperature_c": temp,
                 "params": {"ccscale": scale}, "status": "pass",
                 "measurements": [{"name": n, "value": v, "status": "pass"} for n, v in m.items()]}
                for (mos, res, vdd, temp, scale), m in points[kind]["good"].items()]
            if points[kind]["bad"]:
                return {"status": "error", "error": {"code": "simulation_error"}, "corners": corners}
            return {"status": "pass", "corners": corners}

        tie = {"body_node": "0", "control_body_node": "xdut.sub!"}
        with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(RUN, "HERE", Path(tmp)),
              mock.patch.object(RUN, "git", side_effect=lambda cmd, *args: "" if cmd == "status" else "abc"),
              mock.patch.object(RUN, "find_pdk", return_value=mock.Mock(revision="f7b")),
              mock.patch.object(RUN, "tie_check", return_value=tie),
              mock.patch.object(RUN, "submit", side_effect=submit),
              mock.patch.object(sys, "argv", ["run.py"]), contextlib.redirect_stdout(io.StringIO())):
            if invalid:
                with self.assertRaises(SystemExit) as caught:
                    RUN.main()
                self.assertEqual(caught.exception.code, 1)
            else:
                RUN.main()
            record, = (Path(tmp) / "records").glob("*.md")
            self.assertEqual(RUN.summary(RUN.rows_of(RUN.load(record.stem)))["failed"], int(invalid))
            return record.read_text()

    def test_missing_ac_point_writes_a_failure_record_then_exits_nonzero(self):
        p = parsed(drop={("ac", self.KEY): "missing"})
        p["follower"]["good"][self.KEY] = {**FOLLOWER, "phase_margin_deg": 65.97}
        text = self.run_grid(p, invalid=True)
        self.assertIn("**FAILED**: ac: missing", text)
        self.assertIn("| — | 65.97 | — |", text)
        self.assertIn("simulation_error", text)
        pm = next(line for line in text.splitlines() if line.startswith("| Phase margin |"))
        self.assertIn("| 1/405 | **UNMET** |", pm)

    def test_drift_fails_the_named_step_and_the_grid_count(self):
        p = parsed()
        p["follower"]["good"][self.KEY] = {**FOLLOWER, "phase_margin_deg": 65.97}
        drifting = {**STEP, "v_hi_early": 0.0495}
        self.assertFalse(RUN.step_ok(RUN.derive_step(drifting)))
        p["step"]["good"][self.KEY] = drifting
        text = self.run_grid(p, invalid=True)
        self.assertIn("**FAILED**: step: the output is still moving", text)
        worst = next(line for line in text.splitlines() if "worst follower phase margin of the grid" in line)
        self.assertIn("no result |||| **UNMET**", worst)
        self.assertIn("**1/405** points had an invalid step", text)

    def test_complete_characterization_can_miss_a_draft_target_and_exit_zero(self):
        p = parsed()
        p["slew"]["good"][self.KEY] = {**SLEW, "t_rise": 60e-9}
        text = self.run_grid(p, invalid=False)
        self.assertIn("Every point converged", text)
        self.assertIn("| Slew rate, slower edge | draft ≥ 7.51 V/µs | 5.00 V/µs", text)
        self.assertIn("| 1/405 | **UNMET** |", text)


class Recorded(unittest.TestCase):
    """The figures DR-0005 quotes, recomputed from the stored measurements."""

    ID = "20270101-214034-1627ead"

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
        self.assertTrue(all(r["one_crossing"] and r["follower_one_crossing"] for r in self.rows))
        stored = COMPENSATION / "corners" / self.ID
        for kind in RUN.KINDS:
            deck = stored / f"{kind}.spice"
            self.assertEqual(deck.read_bytes(), (stored.parent / SIZING_RUN / deck.name).read_bytes())
            req = json.loads((stored / f"{kind}.request.json").read_text())
            self.assertEqual(req["analysis"], BENCH.ANALYSES[kind])
            self.assertEqual(req["measurements"], BENCH.measurements()[kind])

    def test_transfer_repeat_reproduces_the_sizing_run(self):
        previous = RUN.load(SIZING_RUN)
        current = RUN.load(self.ID)
        for kind in ("follower", "slew", "step"):
            self.assertEqual(current[kind], previous[kind])
        old = RUN.rows_of(previous)
        self.assertEqual(len(old), 405)
        self.assertTrue(all(not r["failed"] for r in old))
        self.assertAlmostEqual(min(r["ugf"] for r in old), 9.29, places=2)
        self.assertLess(max(abs(a["pm"] - b["pm"]) for a, b in zip(old, self.rows)), 0.0003)
        for m in current["ac"]["good"].values():
            self.assertEqual(m["unity_crossing_count"], 1)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            RUN.report(SIZING_RUN)
        self.assertIn("wrapped phase", output.getvalue())

    def test_previous_run_remains_readable_and_identifies_the_reused_step(self):
        first = RUN.rows_of(RUN.load(RUN.FIRST_RUN))
        self.assertEqual(len(first), 405)
        self.assertTrue(all(not r["failed"] and "follower_pm" not in r for r in first))
        self.assertAlmostEqual(min(r["pm"] for r in first), 70.00, places=2)
        self.assertAlmostEqual(min(r["sr"] for r in first), 4.7153, places=4)
        self.assertEqual(sum(r["sr"] < RUN.DRAFT_SLEW_V_US for r in first), 318)
        step = COMPENSATION / "corners" / RUN.FIRST_RUN / "step.envelope.json"
        self.assertTrue(json.loads(step.read_text())["environment"]["batch_reuse"]["reused"])

    def test_screen_bounds_the_best_worst_case_slew(self):
        with (COMPENSATION / "corners" / self.ID / "screen.csv").open() as f:
            candidates = list(csv.DictReader(f))
        self.assertEqual(len(candidates), 40)
        self.assertEqual({(int(c["side_um"]), int(c["length_um"])) for c in candidates},
                         {(s, l) for s in range(45, 53) for l in range(26, 31)})
        bounds = {}
        for c in candidates:
            passing = min(float(c[k]) for k in c if k.endswith("_deg")) >= RUN.PM_TARGET_DEG
            self.assertEqual(c["eligible"], str(passing))
            if passing:
                bounds[int(c["side_um"]), int(c["length_um"])] = float(c["slew_V_us"])
        self.assertEqual(len(bounds), 10)
        self.assertNotIn((48, 28), bounds)
        self.assertEqual(max(bounds, key=bounds.get), (49, 28))
        deck = (COMPENSATION / "corners" / self.ID / "ac.spice").read_text().splitlines()
        cc, rz = [next(line.split() for line in deck if line.startswith(name))
                  for name in ("XCc ", "XRz ")]
        self.assertTrue({"w=49u", "l=49u"} <= set(cc))
        self.assertTrue({"w=1u", "l=28u"} <= set(rz))
        self.assertAlmostEqual(min(r["sr"] for r in self.rows), bounds.pop((49, 28)))
        self.assertGreater(min(r["sr"] for r in self.rows), max(bounds.values()))

    def test_worst_points_and_verdicts(self):
        self.assertEqual(self.worst("pm"), (66.62, ("ff", "wcs", 1.32, -40.0, 0.8), 0, True))
        self.assertEqual(self.worst("follower_pm"), (65.97, ("ss", "bcs", 1.08, 125.0, 0.8), 0, True))
        self.assertEqual(self.worst("a0"), (79.78, ("ff", "typ", 1.08, 125.0, 1.2), 0, True))
        self.assertEqual(self.worst("gbw")[0::2], (9.45, 0))
        self.assertEqual(self.worst("ugf")[0::2], (9.28, 0))
        self.assertEqual(self.worst("sr"), (5.20, ("ss", "wcs", 1.08, -40.0, 1.2), 270, False))
        # The margin over the target, before rounding.
        low = min(min(r["pm"], r["follower_pm"]) for r in self.rows)
        self.assertGreaterEqual(low, RUN.PM_TARGET_DEG)
        self.assertAlmostEqual(low - RUN.PM_TARGET_DEG, 0.97, places=2)

    def test_slew_misses_by_capacitor_scale_and_edge(self):
        by_scale = {s: sum(r["sr"] < RUN.DRAFT_SLEW_V_US for r in self.rows if r["scale"] == s)
                    for s in BENCH.SCALES}
        self.assertEqual(by_scale, {0.8: 0, 1.0: 135, 1.2: 135})
        self.assertTrue(all(r["sr_rise"] < r["sr_fall"] for r in self.rows))
        self.assertAlmostEqual(max(r["sr"] for r in self.rows), 9.14, places=2)
        self.assertAlmostEqual(min(r["sr"] for r in self.rows if r["scale"] == 0.8), 7.5144, places=4)

    def test_slew_follows_the_tail_current_into_the_capacitor(self):
        ac = RUN.load(self.ID)["ac"]["good"]
        tail = {r["key"]: 1e6 * abs(ac[r["key"]]["ids_m5"]) for r in self.rows}
        rise = [r["sr_rise"] * r["c"] / tail[r["key"]] for r in self.rows]
        fall = [r["sr_fall"] * r["c"] / tail[r["key"]] for r in self.rows]
        self.assertEqual((round(min(rise), 2), round(max(rise), 2)), (0.75, 0.93))
        self.assertEqual((round(min(fall), 2), round(max(fall), 2)), (0.90, 1.02))
        self.assertEqual((round(min(tail.values()), 1), round(max(tail.values()), 1)), (18.5, 23.2))
        by = {r["key"]: r for r in self.rows}
        growth = [by[k[:4] + (0.8,)]["sr_rise"] / by[k[:4] + (1.2,)]["sr_rise"]
                  for k in by if k[4] == 1.0]
        # 1.50 if the capacitor alone is charged, 1.26 if the load is too.
        self.assertEqual((round(min(growth), 2), round(max(growth), 2)), (1.39, 1.45))
        worst = min(self.rows, key=lambda r: r["sr"])
        m = ac[worst["key"]]
        self.assertAlmostEqual(1e6 * abs(m["ids_m10"]) / (1e12 * BENCH.CL + worst["c"]), 7.51, places=2)
        self.assertAlmostEqual(tail[worst["key"]] / worst["c"], 5.90, places=2)

    def test_operating_points_agree_across_passive_variants(self):
        groups = {}
        for r in self.rows:
            groups.setdefault(r["key"][0:1] + r["key"][2:4], []).append(r["margins"])
        spread = sorted(max(max(m[d] for m in g) - min(m[d] for m in g) for d in g[0])
                        for g in groups.values())
        self.assertEqual(len(spread), 45)
        self.assertLess(spread[-1], 0.00011)

    def test_binding_corners_and_the_cold_crossing(self):
        for key in ("pm", "follower_pm"):
            values = [(r["res"], round(r["pm"], 2), round(r["follower_pm"], 2),
                       round(r["follower_pm"] - r["pm"], 2))
                      for _, r in RUN.step_points(self.rows, key)[1:]]
            self.assertEqual(values, [("typ", 74.29, 71.93, -2.36), ("bcs", 68.26, 65.97, -2.29),
                                      ("wcs", 66.62, 67.53, 0.91)])
        self.assertAlmostEqual(max(r["ugf"] for r in self.rows), 60.30, places=2)
        self.assertAlmostEqual(max(r["follower_ugf"] for r in self.rows), 56.29, places=2)

    def test_step_limits_at_every_point(self):
        self.assertTrue(all(RUN.step_ok(r) for r in self.rows))
        worst = max(self.rows, key=lambda r: max(r["os_rise"], r["os_fall"]))
        self.assertEqual(worst["key"], ("ss", "bcs", 1.08, 125.0, 0.8))
        self.assertAlmostEqual(100 * worst["os_rise"], 9.84, places=2)
        self.assertAlmostEqual(100 * worst["os_fall"], 1.41, places=2)
        self.assertAlmostEqual(1e9 * max(max(r["ts_rise"], r["ts_fall"]) for r in self.rows), 102.0)
        self.assertEqual([r["key"] for _, r in RUN.step_points(self.rows)],
                         [("ff", "wcs", 1.32, -40.0, 0.8), ("ss", "typ", 1.08, 125.0, 0.8),
                          ("ss", "bcs", 1.08, 125.0, 0.8), ("ff", "wcs", 1.32, -40.0, 0.8)])
        self.assertEqual(RUN.step_points(self.rows, "follower_pm")[0][1]["key"], worst["key"])

    def test_amplitude_probe_at_the_worst_follower_point(self):
        path = COMPENSATION / "corners" / SIZING_RUN / "step-size.envelope.json"
        points = json.loads(path.read_text())["corners"]
        self.assertEqual(len(points), 18)
        self.assertEqual({RUN.point_key(p) for p in points},
                         {("ss", "bcs", 1.08, 125.0, s) for s in BENCH.SCALES})
        overshoot = {}
        for point in points:
            self.assertEqual(point["status"], "pass")
            p = point["params"]
            m = {item["name"]: item["value"] for item in point["measurements"]}
            rise = (m["v_max"] - m["v_hi"]) / (m["v_hi"] - m["v_lo0"])
            fall = (m["v_lo1"] - m["v_min"]) / (m["v_hi"] - m["v_lo1"])
            size = p["side"], p["rlen"], 2000 * p["halfstep"]
            overshoot.setdefault(p["ccscale"], {})[size] = (round(100 * rise, 2), round(100 * fall, 2))
        self.assertTrue(all(len(group) == 6 for group in overshoot.values()))
        self.assertEqual(overshoot[0.8], {
            (49, 28, 1): (4.14, 4.05), (49, 28, 10): (4.57, 3.67), (49, 28, 100): (9.82, 1.41),
            (52, 27, 1): (3.07, 3.00), (52, 27, 10): (3.43, 2.68), (52, 27, 100): (8.11, 0.96)})

    def test_the_simulated_capacitor_and_resistor_follow_their_axes(self):
        c = {s: {round(r["c"], 4) for r in self.rows if r["scale"] == s} for s in BENCH.SCALES}
        self.assertEqual(c, {0.8: {2.0856}, 1.0: {2.607}, 1.2: {3.1284}})
        r27 = {res: {round(r["r"]) for r in self.rows if r["res"] == res and r["temp"] == 27.0}
               for res in BENCH.RES}
        self.assertEqual(r27, {"typ": {7307}, "bcs": {6394}, "wcs": {8275}})

    def test_dr0004_operating_points_and_gain_still_hold(self):
        import gzip
        dm, di = RUN.dr0004_delta(self.rows)
        self.assertAlmostEqual(dm, 0.2852, places=4)
        self.assertLess(di, 1e-4)
        old = json.loads(gzip.decompress(RUN.DR0004.read_bytes()))
        ref = old["ff@125"]
        hot = next(r for r in self.rows if r["key"] == ("ff", "wcs", 1.32, 125.0, 1.2))
        for device, delta in (("m4c", dm), ("m8c", -0.2631)):
            before = 1e3 * (abs(ref[f"vds_hi_{device}"]) - abs(ref[f"vdss_hi_{device}"]))
            self.assertAlmostEqual(hot["margins"][device] - before, delta, places=4)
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
        tie = json.loads((COMPENSATION / "corners" / self.ID / "tie-check.json").read_text())
        self.assertEqual(tie, {"body_node": "0", "driven": True,
                               "control_body_node": "xdut.sub!", "control_driven": False})


class SlewRevision(unittest.TestCase):
    """Check the revised circuit against the unrounded measurements (#37)."""

    @classmethod
    def setUpClass(cls):
        cls.archive = COMPENSATION / "corners" / SLEW_RUN
        cls.raw = RUN.load(SLEW_RUN)
        cls.rows = RUN.rows_of(cls.raw)

    def test_grid_and_decks_match_the_current_circuit(self):
        self.assertEqual(len(self.rows), 405)
        for kind in RUN.KINDS:
            deck = f"{kind}.spice"
            self.assertEqual((self.archive / deck).read_bytes(), (BENCH.TB / deck).read_bytes())
            request = json.loads((self.archive / f"{kind}.request.json").read_text())
            self.assertEqual(request, BENCH.request(kind, deck, Path("../../../build/osdi")))
            self.assertEqual(set(self.raw[kind]["good"]), set(BENCH.keys()))
            self.assertFalse(self.raw[kind]["bad"])
        self.assertEqual((BENCH.CL, BENCH.SLEW_DRIVE, BENCH.SLEW_WINDOW), (2e-12, 0.3, 0.15))
        self.assertEqual(BENCH.AC_ARGS, "dec 50 1 1e9")
        self.assertEqual((RUN.DRAFT_SLEW_V_US, RUN.PM_TARGET_DEG), (7.51, 65))

    def test_both_edges_and_both_loops_at_every_point(self):
        for r in self.rows:
            self.assertFalse(r["failed"], r["key"])
            m = self.raw["slew"]["good"][r["key"]]
            for edge in ("rise", "fall"):
                self.assertAlmostEqual(r[f"sr_{edge}"], 0.30e-6 / m[f"t_{edge}"])
                self.assertGreaterEqual(r[f"sr_{edge}"], 7.51, r["key"])
            self.assertEqual(r["sr"], min(r["sr_rise"], r["sr_fall"]))
            self.assertLess(r["sr_rise"], r["sr_fall"])
            for kind in ("ac", "follower"):
                loop = self.raw[kind]["good"][r["key"]]
                self.assertEqual(loop["unity_crossing_count"], 1, r["key"])
                self.assertGreaterEqual(loop["phase_margin_deg"], 65, r["key"])
        summary = RUN.summary(self.rows)
        self.assertTrue(all(c["met"] for c in summary["checks"].values()))
        self.assertEqual(summary["step_misses"], 0)
        for key, corner, value in (("pm", SCREEN.COLD, 67.7151),
                                   ("follower_pm", SCREEN.HOT, 66.8964),
                                   ("sr", SCREEN.SLOW, 8.2359)):
            worst = summary["checks"][key]["worst"]
            self.assertEqual(worst["key"], corner)
            self.assertAlmostEqual(worst[key], value, places=4)
        self.assertAlmostEqual(min(r["sr_fall"] for r in self.rows), 9.7097, places=4)

    def test_screen_reproduces_the_baseline_and_the_revised_design(self):
        with (self.archive / "slew-screen.csv").open() as f:
            screen = {(r["source"], float(r["side_um"]), float(r["length_um"])): r
                      for r in csv.DictReader(f)}
        self.assertEqual(set(screen), {(src.name, s, l) for src in (SCREEN.BASELINE, BENCH.TB)
                                       for s, l in SCREEN.SLEW_SIZES})
        for source, side, length in ((SCREEN.BASELINE, 49, 28), (BENCH.TB, 38, 37.5)):
            row = screen[source.name, side, length]
            rows = self.rows if source == BENCH.TB else RUN.rows_of(RUN.load(source.name))
            by_key = {r["key"]: r for r in rows}
            for tag, corner in (("hot", SCREEN.HOT), ("cold", SCREEN.COLD)):
                self.assertAlmostEqual(float(row[f"{tag}_ac_deg"]), by_key[corner]["pm"])
                self.assertAlmostEqual(float(row[f"{tag}_follower_deg"]), by_key[corner]["follower_pm"])
            self.assertAlmostEqual(float(row["slew_V_us"]), by_key[SCREEN.SLOW]["sr"])


if __name__ == "__main__":
    unittest.main()
