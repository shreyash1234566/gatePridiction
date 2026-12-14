import unittest

from audit import cross_paper_collisions, decide, prompt, source_flags, taxonomy_blockers, validate_vote


CONCEPT = {"id": "mt_test", "subject": "Digital Logic", "topic": "Sequential Circuits",
           "micro_topic": "D Latch"}
ROW = {"id": "q_test", "question": {"question_text": "This circuit acts as a D latch.",
                                     "choices": ["D latch", "SR latch"],
                                     "subject": "Wrong old label", "topic": "Wrong old topic",
                                     "micro_topic": "Wrong old micro"},
       "source_flags": []}
VOTE = {"status": "accepted", "concept_id": "mt_test", "tested_skill": "Recognize a D latch",
        "solution_outline": "The circuit holds or loads its input.",
        "evidence_quotes": ["D latch"], "explanation": "The input controls storage.",
        "confidence": 0.9, "proposed_subject": "", "proposed_topic": "",
        "proposed_micro_topic": ""}


class AuditTests(unittest.TestCase):
    def test_old_label_is_hidden(self):
        system, user = prompt(ROW, [CONCEPT], "blind")
        self.assertIn("independent", system)
        self.assertNotIn("Wrong old label", user)
        self.assertNotIn("Wrong old topic", user)

    def test_evidence_must_be_present_in_question(self):
        bad = {**VOTE, "evidence_quotes": ["unsupported claim"]}
        with self.assertRaises(ValueError):
            validate_vote(bad, ROW, {"mt_test": CONCEPT})

    def test_three_votes_and_source_required(self):
        votes = [{"vote": VOTE} for _ in range(3)]
        self.assertEqual(decide(ROW, votes)["status"], "accepted")
        flagged = {**ROW, "source_flags": ["possible_missing_figure_or_code"]}
        self.assertEqual(decide(flagged, votes)["status"], "provisional")

    def test_three_of_four_can_resolve_base_disagreement(self):
        other = {**VOTE, "concept_id": "mt_other"}
        votes = [{"vote": VOTE}, {"vote": other}, {"vote": VOTE}, {"vote": VOTE}]
        self.assertEqual(decide(ROW, votes)["status"], "accepted")

    def test_unanimous_taxonomy_alias_is_counted_as_target(self):
        alias = {**VOTE, "concept_id": "mt_alias"}
        votes = [{"vote": alias}, {"vote": VOTE}, {"vote": VOTE}]
        result = decide(ROW, votes, {"mt_test"}, {"mt_alias": "mt_test"})
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["concept_id"], "mt_test")

    def test_taxonomy_must_be_fully_resolved_before_labeling(self):
        data = {"catalog": [CONCEPT]}
        group = {"subject": "Digital Logic", "topic": "Sequential Circuits",
                 "topic_status": "consensus_keep", "missing_microtopic_proposals": [],
                 "concepts": [{**CONCEPT, "status": "consensus_keep"}]}
        self.assertEqual(taxonomy_blockers(data, {"topics": [group]}), [])
        incomplete = {**group, "concepts": [{**CONCEPT, "status": "needs_review"}]}
        self.assertTrue(taxonomy_blockers(data, {"topics": [incomplete]}))
        gap = {**group, "missing_microtopic_proposals": [{"name": "D Flip-Flop", "vote_count": 3}]}
        self.assertTrue(taxonomy_blockers(data, {"topics": [gap]}))

    def test_2011_missing_test_case_table_is_flagged(self):
        question = {"question_text": "Black box testing. [Table of Test Cases T1 to T6]"}
        reference = {"question_number": 47, "official_paper_url": "https://example.org/paper.pdf",
                     "source_text_verified": True}
        self.assertIn("possible_missing_figure_or_code", source_flags(question, reference))

    def test_2011_omitted_circuit_marker_is_flagged(self):
        question = {"question_text": "Consider the following circuit. . If P is 0, what follows?"}
        reference = {"question_number": 50, "official_paper_url": "https://example.org/paper.pdf",
                     "source_text_verified": True}
        self.assertIn("possible_missing_figure_or_code", source_flags(question, reference))

    def test_near_copied_papers_block_publication_instead_of_merging(self):
        questions = [{"paper_id": paper, "question_text": f"unique-{number}"}
                     for paper in ("A", "B") for number in range(10)]
        self.assertEqual(cross_paper_collisions(questions), [
            {"paper_ids": ["A", "B"], "shared_question_texts": 10}])


if __name__ == "__main__":
    unittest.main()
