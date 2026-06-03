import unittest
from evaluation import clean_text, extract_keywords, keyword_coverage, length_score

class TestEvaluation(unittest.TestCase):
    def test_clean_text(self):
        self.assertEqual(clean_text("Hello!!! World"), "hello world")

    def test_extract_keywords(self):
        keywords = extract_keywords("The database is used for storage of data")
        self.assertIn("database", keywords)
        self.assertIn("storage", keywords)

    def test_keyword_coverage(self):
        score = keyword_coverage("database normalization tables", {"database", "normalization", "tables", "redundancy"})
        self.assertEqual(score, 0.75)

    def test_length_score(self):
        score = length_score("this is a short answer", "this is a slightly longer model answer for testing")
        self.assertTrue(0 <= score <= 1)

if __name__ == "__main__":
    unittest.main()
