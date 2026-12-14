import unittest

from ocr_pdf import QUESTION_LINE, ordered
from ocr_match import best_page_match


class OcrTests(unittest.TestCase):
    def test_visual_rows_override_ocr_column_order(self):
        lines = [
            {"text": "Q.2", "x": 10, "y": 100},
            {"text": "Q.1", "x": 10, "y": 20},
            {"text": "First stem", "x": 50, "y": 21},
            {"text": "Second stem", "x": 50, "y": 101},
        ]
        self.assertEqual([line["text"] for line in ordered(lines)],
                         ["Q.1", "First stem", "Q.2", "Second stem"])

    def test_historical_question_number_styles(self):
        for value in ("Q.I", "Q. 55", "Q.NO. 1", "Question Number : 2"):
            self.assertRegex(value, QUESTION_LINE)

    def test_ocr_location_is_tentative(self):
        pages = [{"page": 2, "reading_order_lines": [
            {"text": "In a compiler keywords are recognized during", "x": 50, "y": 20},
        ]}]
        found = best_page_match("In a compiler keywords are recognized during", pages)
        self.assertEqual(found["page"], 2)
        self.assertEqual(found["score"], 1.0)


if __name__ == "__main__":
    unittest.main()
