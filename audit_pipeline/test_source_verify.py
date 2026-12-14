import importlib.util
import unittest

if importlib.util.find_spec("pypdf"):
    from source_verify import choices_present, select_source_match, similarity
    from taxonomy_review import syllabus_sections


@unittest.skipUnless(importlib.util.find_spec("pypdf"), "pypdf not installed in this Python")
class SourceVerificationTests(unittest.TestCase):
    def test_short_stem_is_not_penalized_by_options(self):
        self.assertGreaterEqual(similarity("The antonym of protagonist is ____.",
                                           "The antonym of protagonist is _____. (A) antagonist (B) hero"), 0.95)

    def test_choice_mismatch_blocks_source_match(self):
        self.assertFalse(choices_present(["(A) 10", "(B) 20"], "(A) 10 (B) 30"))
        self.assertTrue(choices_present(["(A) 10", "(B) 20"], "(A) 10 (B) 20"))

    def test_missing_dataset_item_does_not_shift_source_question_numbers(self):
        question = {"question_text": "The second question asks about a stack.",
                    "choices": ["(A) push", "(B) pop"]}
        candidates = {
            1: [(2, "The first question asks about a tree. (A) push (B) pop")],
            2: [(3, "The second question asks about a stack. (A) push (B) pop")],
        }
        number, score, page, _, choices_match = select_source_match(question, candidates)
        self.assertEqual(number, 2)
        self.assertEqual(page, 3)
        self.assertGreaterEqual(score, 0.95)
        self.assertTrue(choices_match)

    def test_section_splitting(self):
        sections = syllabus_sections("Section 1: Mathematics. Section 2: Logic.")
        self.assertIn("Mathematics", sections[1])
        self.assertIn("Logic", sections[2])


if __name__ == "__main__":
    unittest.main()
