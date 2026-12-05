import unittest
from run import Operation, check, generate


class LedgerTests(unittest.TestCase):
    def test_duplicate_reversal(self):
        ops = [Operation("post", 1, 100), Operation("reverse", 1), Operation("reverse", 1)]
        self.assertIsNone(check(ops))
        failure = check(ops, faulty=True)
        self.assertEqual((failure["step"], failure["expected"], failure["actual"]), (3, 0, -100))

    def test_reversal_before_post_and_duplicate_post(self):
        ops = [Operation("reverse", 1), Operation("post", 1, 100), Operation("post", 1, 999)]
        self.assertIsNone(check(ops))

    def test_reproducible_sequences(self):
        self.assertEqual(generate(42, 30), generate(42, 30))
        self.assertTrue(any(check(generate(s, 30), faulty=True) for s in range(42, 142)))
        self.assertTrue(all(check(generate(s, 30)) is None for s in range(42, 142)))


if __name__ == "__main__":
    unittest.main()
