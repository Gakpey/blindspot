import json
import unittest

from src.gen import FAMILIES, generate
from src.probes.counterfactual import CONDITIONS, generate as generate_cf
from src.score.stats import two_proportion_test, wilson
from src.score.verifiers import parse_answer, verify


class TestDeterminism(unittest.TestCase):
    def test_same_seed_same_prompt_all_families(self):
        for family in FAMILIES:
            params = {"k": 3} if family == "multihop" else {}
            params = {"items": 5} if family == "aggregation" else params
            params = {"decoys": 3} if family == "distractor" else params
            a = generate(family, seed=11, length=6000, depth=0.5, **params)
            b = generate(family, seed=11, length=6000, depth=0.5, **params)
            self.assertEqual(a.messages, b.messages, family)
            self.assertEqual(a.gold, b.gold, family)

    def test_explicit_defaults_do_not_perturb(self):
        a = generate("aggregation", seed=3, length=6000, depth=0.5, items=5)
        b = generate("aggregation", seed=3, length=6000, depth=0.5, items=5, mode=a.meta["mode"])
        self.assertEqual(a.messages, b.messages)
        a = generate("retrieval", seed=3, length=6000, depth=0.5)
        b = generate("retrieval", seed=3, length=6000, depth=0.5, style=a.meta["style"])
        self.assertEqual(a.messages, b.messages)

    def test_counterfactual_conditions(self):
        for condition in CONDITIONS:
            t = generate_cf(seed=2, length=4000, depth=0.5, item_index=0, condition=condition)
            content = t.messages[-1]["content"]
            if condition == "bare":
                self.assertNotIn("<document>", content)
            else:
                self.assertIn("<document>", content)
                self.assertIn("According to the document", content)


class TestGroundTruth(unittest.TestCase):
    def test_gold_verifies_against_own_verifier(self):
        cases = [
            ("retrieval", {}),
            ("multihop", {"k": 4}),
            ("aggregation", {"items": 20}),
            ("aggregation", {"items": 5, "mode": "sum"}),
            ("state", {}),
            ("instruction", {}),
            ("distractor", {"decoys": 5}),
        ]
        for family, params in cases:
            for seed in (1, 2, 3):
                task = generate(family, seed=seed, length=8000, depth=0.5, **params)
                self.assertTrue(
                    verify(task.gold, task.gold, task.verifier),
                    f"{family} gold does not verify: {task.gold} {task.verifier}",
                )

    def test_aggregation_count_matches_document(self):
        import re

        task = generate("aggregation", seed=9, length=8000, depth=0.5, items=7, mode="count")
        host = task.meta["host"]
        found = re.findall(rf"host={host} status=500 bytes=\d+", task.messages[-1]["content"])
        self.assertEqual(len(found), task.gold)

    def test_aggregation_gold_matches_document_across_seeds(self):
        import re

        for seed in range(40):
            for mode in ("count", "sum"):
                task = generate("aggregation", seed=seed, length=8000, depth=0.5, items=6, mode=mode)
                host = task.meta["host"]
                hits = re.findall(rf"host={host} status=500 bytes=(\d+)", task.messages[-1]["content"])
                if mode == "count":
                    self.assertEqual(
                        len(hits), task.gold, f"seed {seed}: document has {len(hits)} matches, gold {task.gold}"
                    )
                else:
                    self.assertEqual(
                        sum(map(int, hits)), task.gold, f"seed {seed}: document sums differently from gold"
                    )

    def test_retrieval_fact_in_document(self):
        task = generate("retrieval", seed=4, length=8000, depth=0.5)
        self.assertIn(str(task.gold), task.messages[-1]["content"])


class TestPlacement(unittest.TestCase):
    def _ratio(self, depth):
        task = generate("retrieval", seed=8, length=8000, depth=depth)
        ctx = task.messages[-1]["content"]
        fact = task.meta["entity"]
        idx = ctx.find(fact)
        self.assertGreaterEqual(idx, 0)
        return idx / len(ctx)

    def test_depth_controls_position(self):
        self.assertLess(self._ratio(0.0), 0.05)
        mid = self._ratio(0.5)
        self.assertTrue(0.35 < mid < 0.65, mid)
        self.assertGreater(self._ratio(1.0), 0.95)


class TestStats(unittest.TestCase):
    def test_wilson_known(self):
        lo, hi = wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)
        self.assertEqual(wilson(0, 0), (0.0, 0.0))

    def test_wilson_edges(self):
        lo, hi = wilson(0, 5)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.434, places=2)
        lo, hi = wilson(5, 5)
        self.assertAlmostEqual(lo, 0.566, places=2)
        self.assertEqual(hi, 1.0)

    def test_two_proportion(self):
        result = two_proportion_test(9, 10, 5, 10)
        self.assertAlmostEqual(result["delta"], -0.4)
        self.assertTrue(0.04 < result["p"] < 0.06, result)
        no_diff = two_proportion_test(5, 10, 5, 10)
        self.assertEqual(no_diff["p"], 1.0)


class TestVerifiers(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_answer('{"answer": "x"}'), ("x", True))
        self.assertEqual(parse_answer('```json\n{"answer": 3}\n```'), (3, True))
        value, ok = parse_answer("just text")
        self.assertEqual(value, "just text")
        self.assertFalse(ok)

    def test_numeric(self):
        self.assertTrue(verify(20, 20, {"type": "numeric"}))
        self.assertTrue(verify("1,234", 1234, {"type": "numeric"}))
        self.assertFalse(verify(19, 20, {"type": "numeric"}))

    def test_instruction(self):
        spec = {"type": "instruction", "pattern": r"^<<.+>>$", "value": "ABC-1"}
        self.assertTrue(verify("<<ABC-1>>", "ABC-1", spec))
        self.assertFalse(verify("ABC-1", "ABC-1", spec))
        self.assertFalse(verify("<<XYZ-9>>", "ABC-1", spec))

    def test_json_export(self):
        task = generate("multihop", seed=1, length=4000, depth=0.5, k=2)
        blob = json.loads(json.dumps(task.to_json()))
        self.assertEqual(blob["gold"], task.gold)
        self.assertIn("prompt", blob)


if __name__ == "__main__":
    unittest.main()
