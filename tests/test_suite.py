import unittest

from testbench.suite import BadSuite, parse


class Suite(unittest.TestCase):
    def test_csv_and_jsonl(self):
        a = parse("question,answer,check\n2+2?,4,number\n", "csv")
        b = parse('{"question":"2+2?","answer":4,"check":"number"}\n\n', "jsonl")
        self.assertEqual(a, b)
        self.assertIn("Question: 2+2?", a[0].prompt())

    def test_mistakes_say_where(self):
        for raw, hint in (("question,answer\nx,\n", "question 1"), ("question,answer,check\nx,y,magic\n", "must be one of"),
                          ("question,answer,check\nx,ten,number\n", "plain numbers"), ("question,answer\n", "no questions"),
                          ("id,question,answer\na,x,y\na,x,y\n", "used twice")):
            with self.assertRaisesRegex(BadSuite, hint):
                parse(raw, "csv")
        with self.assertRaises(BadSuite):
            parse("{broken", "jsonl")
