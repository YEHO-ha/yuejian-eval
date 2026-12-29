import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
P8 = os.path.join(HERE, "agent", "benchmarks", "P8_CHALLENGE_100.json")
P7 = os.path.join(HERE, "agent", "benchmarks", "P7_TASKS_120.json")


class P8ChallengeIsolationTest(unittest.TestCase):
    def test_frozen_hash_and_category_counts(self):
        with open(P8, encoding="utf-8-sig") as fh:
            tasks = json.load(fh)
        with open(P8 + ".sha256", encoding="utf-8") as fh:
            expected = fh.read().split()[0]
        actual = hashlib.sha256(open(P8, "rb").read()).hexdigest()
        self.assertEqual(actual, expected)
        self.assertEqual(len(tasks), 100)
        self.assertEqual(len({t["id"] for t in tasks}), 100)
        counts = {}
        for t in tasks:
            counts[t["category"]] = counts.get(t["category"], 0) + 1
        self.assertEqual(counts, {
            "A_natural_language": 15, "B_multilingual": 15,
            "C_multiturn": 10, "D_combinations": 10,
            "E_conditional": 10, "F_unknown_fields": 10,
            "G_incompatible": 8, "H_failure": 7,
            "I_memory_continue": 8, "J_complex_diagnosis": 7,
        })
        self.assertEqual(sum(1 for t in tasks if t["expected"].get("execute")), 30)

    def test_tasks_are_not_p7_examples(self):
        with open(P8, encoding="utf-8-sig") as fh:
            p8 = json.load(fh)
        with open(P7, encoding="utf-8-sig") as fh:
            p7 = json.load(fh)
        p7_text = {t.get("text") for t in p7}
        p8_text = {t.get("text") for t in p8}
        self.assertFalse(p8_text & p7_text)
        # The challenge must not be imported by the planner or prompt builder.
        for name in (os.path.join(HERE, "agent", "planner.py"),
                     os.path.join(HERE, "agent", "prompt_builder.py")):
            with open(name, encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotIn("P8_CHALLENGE_100", text, name)

    def test_category_filter_is_real_and_bounded(self):
        from agent.benchmarks.run_p8_bench import main
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "subset.json")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = main(["--planner", "rule", "--categories",
                           "D_combinations,J_complex_diagnosis", "--limit", "12",
                           "--out", out])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["n_tasks"], 12)
            self.assertEqual({r["category"] for r in data["rows"]},
                             {"D_combinations", "J_complex_diagnosis"})


if __name__ == "__main__":
    unittest.main()
