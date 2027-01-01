import unittest

from testbench.checks import final_answer, mark


class Marking(unittest.TestCase):
    def yes(self, *a, **k): self.assertTrue(mark(*a, **k)[0], a)
    def no(self, *a, **k): self.assertFalse(mark(*a, **k)[0], a)

    def test_finds_the_final_answer(self):
        self.assertEqual(final_answer("Think.\nAnswer: 5\nWait.\n**Answer:** 7"), "7")
        self.assertEqual(final_answer("First\nLast line"), "Last line")
        self.assertEqual(final_answer(""), "")

    def test_numbers(self):
        for good in ("Answer: 1,250", "Answer: KES 1250", "**Answer: 1250.00**", "Answer: 1 250"):
            self.yes("number", "1250", good)
        for bad in ("Answer: 125", "Answer: 1250 or 1300", "Answer: unknown", "Answer: 12500", ""):
            self.no("number", "1250", bad)
        self.yes("number", "-4", "Answer: \u22124")
        self.yes("number", "3.14", "Answer: 3.141", tolerance=0.01)

    def test_choice(self):
        for good in ("Answer: B", "Answer: (b)", "Answer: B. Nairobi"):
            self.yes("choice", "B", good)
        for bad in ("Answer: A", "Answer: Both", "Answer: ?"):
            self.no("choice", "B", bad)

    def test_words(self):
        self.yes("exact", "United States|USA", "Answer: usa.")
        self.no("exact", "yes", "Answer: yes, but not always")
        self.yes("contains", "Friday", "Answer: on Friday at 10")
        self.no("contains", "art", "Answer: a party")
