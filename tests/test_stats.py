import random
import unittest

from testbench.stats import advice, comparisons, holm, interval, paired, score


def rows(model, right, n, cost=0.001):
    return [{"model": model, "id": f"q{i}", "right": i < right, "seconds": 1, "cost": cost} for i in range(n)]


class Stats(unittest.TestCase):
    def test_interval(self):
        lo, hi = interval(2, 7)
        self.assertAlmostEqual(lo, 0.0367, 3); self.assertAlmostEqual(hi, 0.7096, 3)
        self.assertEqual(interval(0, 0), (0.0, 1.0)); self.assertEqual(interval(5, 5)[1], 1.0)

    def test_only_disagreements_count(self):
        a = {f"q{i}": True for i in range(100)}
        b = {**a, **{f"q{i}": False for i in range(6)}}
        self.assertEqual(paired(a, b), (6, 0, 2 / 64))
        self.assertEqual(paired(a, a), (0, 0, 1.0))
        self.assertEqual(paired({"x": True}, {"y": False}), (0, 0, 1.0))

    def test_holm(self):
        for got, want in zip(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06]):
            self.assertAlmostEqual(got, want)

    def test_equal_models_are_rarely_called_different(self):
        rng, false = random.Random(1), 0
        for _ in range(400):
            a, b = ({str(i): rng.random() < 0.7 for i in range(40)} for _ in range(2))
            false += paired(a, b)[2] < 0.05
        self.assertLessEqual(false / 400, 0.05)

    def test_failed_calls_are_not_wrong_answers(self):
        s = score(rows("a", 3, 4) + [{"model": "a", "id": "z", "error": "x"}, {"model": "a", "id": "q0", "error": "x"}])[0]
        self.assertEqual((s.right, s.asked, s.failed), (3, 4, 1))

    def test_advice_does_not_overclaim(self):
        close = advice(score(rows("big", 19, 20, 0.01) + rows("small", 17, 20, 0.001)))
        self.assertIn("too small to show", close); self.assertIn("small costs less", close)
        self.assertIn("unlikely to be luck", advice(score(rows("big", 38, 40) + rows("small", 20, 40))))
        self.assertIn("nothing to compare", advice(score(rows("big", 1, 2))))
        self.assertEqual(advice([]), "No model has answered yet.")

    def test_unknown_cost_is_not_free(self):
        self.assertIsNone(score(rows("a", 1, 2, None))[0].cost)
        self.assertEqual(len(comparisons(score(rows("a", 1, 2) + rows("b", 1, 2) + rows("c", 1, 2)))), 3)
