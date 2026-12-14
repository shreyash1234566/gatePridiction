import unittest

from web_review import check_url, frozen_catalog, question_ready, require_source_ready, taxonomy_ready
from taxonomy_review import grouped_catalog


class WebReviewTests(unittest.TestCase):
    def test_unverified_question_cannot_be_sent(self):
        with self.assertRaisesRegex(SystemExit, "source is not ready"):
            require_source_ready({"id": "q_test", "source_flags": ["source_text_unverified"]})
        require_source_ready({"id": "q_test", "source_flags": []})

    def test_2011_historical_subject_gap_blocks_freeze(self):
        data = {"questions": [{"question": {"paper_id": "GATE_CS_2011"}}],
                "catalog": [{"subject": "Algorithms"}]}
        with self.assertRaisesRegex(SystemExit, "Software Engineering"):
            frozen_catalog(data)
    def test_official_spatial_aptitude_has_its_own_topic(self):
        groups = {(subject, topic): concepts for subject, topic, concepts in grouped_catalog()}
        spatial = {concept['micro_topic'] for concept in
                   groups['General Aptitude', 'Spatial Aptitude']}
        reasoning = {concept['micro_topic'] for concept in
                     groups['General Aptitude', 'Reasoning and Logic']}
        self.assertIn('Paper Folding and Cutting', spatial)
        self.assertNotIn('Paper Folding and Cutting', reasoning)
        self.assertIn('Shape Translation, Rotation, and Scaling', spatial)

    def test_web_site_provenance(self):
        check_url("web_chatgpt", "https://chatgpt.com/c/example")
        with self.assertRaises(SystemExit):
            check_url("web_chatgpt", "https://unrelated.example/c/example")

    def test_third_question_review_needs_two_blind_reviews(self):
        row = {"id": "q_test"}
        history = {("q_test", "web_chatgpt"): {"vote": {"status": "ambiguous"}}}
        self.assertFalse(question_ready(row, "web_glm", history, {}))

    def test_fourth_review_only_for_disagreement(self):
        row = {"id": "q_test"}
        same = {"vote": {"status": "ambiguous"}}
        history = {(row["id"], slot): same for slot in
                   ("web_chatgpt", "web_deepseek", "web_glm")}
        self.assertFalse(question_ready(row, "web_gemini", history, {}))
        history[row["id"], "web_glm"] = {"vote": {"status": "evidence_unavailable"}}
        self.assertTrue(question_ready(row, "web_gemini", history, {}))
        history[row["id"], "web_gemini"] = {"vote": {"status": "ambiguous"}}
        self.assertFalse(question_ready(row, "web_claude", history, {}))

    def test_fifth_review_when_four_have_no_three_vote_consensus(self):
        row = {"id": "q_test"}
        history = {
            (row["id"], "web_chatgpt"): {"vote": {"status": "ambiguous"}},
            (row["id"], "web_deepseek"): {"vote": {"status": "ambiguous"}},
            (row["id"], "web_glm"): {"vote": {"status": "evidence_unavailable"}},
            (row["id"], "web_gemini"): {"vote": {"status": "evidence_unavailable"}},
        }
        self.assertTrue(question_ready(row, "web_claude", history, {}))

    def test_fourth_taxonomy_review_only_for_disagreement(self):
        group = ("Algorithms", "Sorting", [])
        same = {"vote": {"topic_verdict": "keep", "micro_decisions": [],
                         "missing_microtopics": []}}
        history = {(group[0], group[1], slot): same for slot in
                   ("web_chatgpt", "web_deepseek", "web_glm")}
        self.assertFalse(taxonomy_ready(group, "web_gemini", history))
        history[group[0], group[1], "web_glm"] = {
            "vote": {"topic_verdict": "rename", "micro_decisions": [],
                     "missing_microtopics": []}}
        self.assertTrue(taxonomy_ready(group, "web_gemini", history))

    def test_fifth_taxonomy_review_for_two_two_split(self):
        group = ("Algorithms", "Sorting", [])
        keep = {"vote": {"topic_verdict": "keep", "micro_decisions": [],
                         "missing_microtopics": []}}
        rename = {"vote": {"topic_verdict": "rename", "micro_decisions": [],
                           "missing_microtopics": []}}
        history = {(group[0], group[1], slot): vote for slot, vote in (
            ("web_chatgpt", keep), ("web_deepseek", keep),
            ("web_glm", rename), ("web_gemini", rename))}
        self.assertTrue(taxonomy_ready(group, "web_claude", history))


if __name__ == "__main__":
    unittest.main()
