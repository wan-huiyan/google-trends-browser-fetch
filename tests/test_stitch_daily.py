"""stitch_daily.py against synthetic data with a known answer."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/google-trends-browser-fetch/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "examples"))

import pandas as pd  # noqa: E402

import stitch_daily  # noqa: E402
import synthetic  # noqa: E402


def quiet(function, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        return function(*args), out.getvalue()


class ChainOfChunks(unittest.TestCase):
    def test_exact_chunks_give_back_the_true_shape(self):
        """Rescaled, unrounded windows of one series: any error is the script's."""
        real = synthetic.truth(seed=1)
        exact, first = [], 0
        while first < len(real):
            window = real.iloc[first:first + 75]
            exact.append((100 * window / window.max()).to_frame())
            first += 60
        self.assertGreaterEqual(len(exact), 4)
        (stitched, _), _ = quiet(stitch_daily.stitch, exact)
        self.assertLess(synthetic.error_pct(stitched[synthetic.TERM], real), 1e-6)


class Command(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.real = synthetic.truth(seed=2)
        self.paths = []
        for i, chunk in enumerate(synthetic.chunks(self.real)):
            self.paths.append(str(self.dir / f"chunk_{i:02d}.csv"))
            synthetic.write_csv(chunk, self.paths[-1])
        self.out = str(self.dir / "daily.csv")

    def run_main(self, *args):
        try:
            return quiet(stitch_daily.main, [*args, "--out", self.out, "--quality-out", str(self.dir / "q.json")])
        except SystemExit as exc:
            return exc.code, ""

    def reference(self, shift_days=0):
        series = self.real.iloc[shift_days:]
        path = self.dir / "weekly.csv"
        synthetic.write_csv(synthetic.weekly_reference(series), path, column="Week")
        return str(path)

    def series(self):
        return pd.read_csv(self.out, index_col="date", parse_dates=True)[synthetic.TERM]

    def quality(self):
        return json.loads((self.dir / "q.json").read_text())

    def test_files_in_any_order_without_a_reference(self):
        code, text = self.run_main(*reversed(self.paths))
        self.assertEqual(code, 0, text)
        self.assertLess(synthetic.error_pct(self.series(), self.real), 1.0)
        self.assertLess(self.quality()["stitching"][synthetic.TERM]["overlap_error_pct"], 1.0)
        self.assertIn("overlap error", text)

    def test_reference_weeks_starting_on_sunday_or_monday(self):
        """synthetic.START is a Sunday; dropping one day gives Monday weeks."""
        for shift in (0, 1):
            code, text = self.run_main(*self.paths, "--reference-weekly", self.reference(shift))
            self.assertEqual(code, 0, text)
            q = self.quality()["calibration"][synthetic.TERM]
            self.assertLess(q["weekly_error_pct"], 1.0, f"shift {shift}: {q}")
            self.assertGreater(q["daily_weekly_corr"], 0.99)

    def test_old_chunks_json_command_still_works(self):
        plan = self.dir / "chunks.json"
        plan.write_text(json.dumps([{"filename": p} for p in self.paths]))
        code, text = self.run_main("--chunks", str(plan), "--reference-weekly", self.reference())
        self.assertEqual(code, 0, text)

    def test_files_that_share_no_day_are_refused(self):
        code, text = self.run_main(self.paths[0], self.paths[2])
        self.assertEqual(code, 2)
        self.assertIn("scale is unknown", text)
        self.assertFalse(Path(self.out).exists())

    def test_an_overlap_of_zeros_is_refused(self):
        a = pd.DataFrame({"t": [50, 0, 0]}, index=pd.date_range("2025-01-01", periods=3))
        b = pd.DataFrame({"t": [0, 0, 80]}, index=pd.date_range("2025-01-02", periods=3))
        with self.assertRaises(stitch_daily.StitchError):
            stitch_daily.stitch([a, b])

    def test_different_terms_are_refused(self):
        other = self.dir / "other.csv"
        other.write_text("Day,another term\n2025-03-01,5\n")
        code, text = self.run_main(self.paths[0], str(other))
        self.assertEqual(code, 2)
        self.assertIn("different terms", text)

    def test_missing_file_and_bad_input_are_errors(self):
        self.assertEqual(self.run_main(self.paths[0], str(self.dir / "absent.csv"))[0], 2)
        junk = self.dir / "junk.csv"
        junk.write_text("<html>blocked</html>\n")
        self.assertEqual(self.run_main(self.paths[0], str(junk))[0], 2)

    def test_a_monthly_reference_is_refused(self):
        monthly = self.dir / "monthly.csv"
        monthly.write_text(f"Date,{synthetic.TERM}\n2025-01-01,50\n2025-02-01,60\n2025-03-01,70\n")
        code, text = self.run_main(*self.paths, "--reference-weekly", str(monthly))
        self.assertEqual(code, 2)
        self.assertIn("not weekly", text)

    def test_less_than_one_is_read_as_a_half(self):
        path = self.dir / "low.csv"
        path.write_text("Category: All categories\n\nDay,rare: (United Kingdom)\n2025-01-01,<1\n2025-01-02,3\n")
        frame = stitch_daily.load_trends_csv(str(path))
        self.assertEqual(list(frame["rare"]), [0.5, 3.0])

    def test_pytrends_partial_flag_is_not_a_term(self):
        path = self.dir / "pytrends.csv"
        path.write_text("date,shoes,isPartial\n2025-01-01,40,False\n2025-01-02,55,True\n")
        frame = stitch_daily.load_trends_csv(str(path))
        self.assertEqual(list(frame.columns), ["shoes"])
        self.assertEqual(list(frame["shoes"]), [40, 55])

    def refused(self, says, *args):
        code, text = self.run_main(*args)
        self.assertEqual(code, 2, text)
        self.assertIn(says, text)
        self.assertFalse(Path(self.out).exists())

    def test_days_with_a_date_but_no_value_are_refused(self):
        path = self.dir / "blank.csv"
        path.write_text("Day,shoes\n2025-01-01,40\n2025-01-02,\n2025-01-03,50\n")
        self.refused("1 days have no value for 'shoes', first 2025-01-02", str(path))

    def test_one_term_in_two_countries_is_refused(self):
        path = self.dir / "geo.csv"
        path.write_text("Day,shoes: (United Kingdom),shoes: (France)\n2025-01-01,40,50\n2025-01-02,41,51\n")
        self.refused("two columns for the same term", str(path), str(path))

    def test_hourly_files_are_refused(self):
        path = self.dir / "hourly.csv"
        path.write_text("Time,shoes\n2025-01-01T00,40\n2025-01-01T01,41\n")
        self.refused("hourly", str(path))

    def test_a_plan_of_the_wrong_shape_is_refused(self):
        plan = self.dir / "plan.json"
        plan.write_text('{"chunks": []}')
        self.refused("not a list of chunks", "--chunks", str(plan))

    def test_no_files_and_no_plan_is_refused(self):
        self.assertEqual(self.run_main()[0], 2)


class RealDownloads(unittest.TestCase):
    def test_readme_figures_for_the_real_files(self):
        """The README quotes these; if they move, change the README too."""
        import compare_real
        expected = {"sunscreen": (3.8, 0.7, 0.5), "ice cream": (7.7, 0.4, 0.3)}
        for term, figures in expected.items():
            r = compare_real.compare(term)
            got = tuple(round(r[k], 1) for k in ("simple_error", "stitched_error", "overlap_error"))
            self.assertEqual(got, figures, term)


if __name__ == "__main__":
    unittest.main()
