"""A broken or overwritten baseline must never report a perfect match."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch, mock_open

import bench_recognizer as bench


class BenchRecognizer(unittest.TestCase):
    def test_bad_baselines_are_rejected_before_timing_or_saving(self):
        for data in ("[]", '["only one"]', "{}", "[null]", "["):
            with self.subTest(data=data), patch("builtins.open", mock_open(read_data=data)) as files, \
                    patch.object(bench.t, "load_mod") as load, redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as stopped:
                    bench.main(["--compare", "saved.json", "--save", "saved.json"])
                self.assertEqual(2, stopped.exception.code)
                load.assert_not_called()
                files().write.assert_not_called()

    def test_refreshing_the_baseline_compares_with_the_previous_run(self):
        text = StringIO()
        with patch.object(bench, "SEALS", 1), patch.object(bench.t, "load_mod"), \
                patch.object(bench, "make_seals", return_value=[[]]), patch.object(bench.t, "lua_strokes"), \
                patch.object(bench, "signature", return_value="new"), redirect_stdout(text), \
                patch("builtins.open", mock_open(read_data='["old"]')) as files:
            bench.main(["--compare", "saved.json", "--save", "saved.json"])
        self.assertIn("same results: 0/1", text.getvalue())
        self.assertIn("was old", text.getvalue())
        self.assertIn("new", "".join(c.args[0] for c in files().write.call_args_list))

    def test_swapping_angles_changes_the_result_even_if_the_angles_are_the_same(self):
        a = "sign:pull@10:0.8000 sign:column@20:0.7500"
        b = "sign:pull@20:0.8000 sign:column@10:0.7500"
        self.assertNotEqual(bench.turns(a), bench.turns(b))
        self.assertEqual(bench.turns(a), bench.turns(a.replace("0.8000", "0.8500")))
