import unittest

from app.query_router import QueryRequest, QueryType, route_query, validate_plan
from app.answer_contracts import (
    AnswerClaim, EvidenceReference, GroundedAnswer, validate_grounded_answer,
)

ENTITY = "entity:" + "a" * 64


class QueryRouterTests(unittest.TestCase):
    def test_routes_path_question_and_extracts_only_stable_entity_id(self):
        plan = route_query(QueryRequest(f"How is this connected? {ENTITY}", limit=10))
        self.assertEqual(plan.query_type, QueryType.INVESTIGATION_PATHS)
        self.assertEqual(plan.entity_id, ENTITY)
        self.assertTrue(plan.requires_entity_id)
        validate_plan(plan)

    def test_path_question_without_entity_fails_closed(self):
        plan = route_query(QueryRequest("Show the relationship path between decisions"))
        self.assertEqual(plan.query_type, QueryType.INVESTIGATION_PATHS)
        with self.assertRaises(ValueError):
            validate_plan(plan)

    def test_routes_natural_language_connection_question(self):
        plan = route_query(QueryRequest(f"How is this connected? {ENTITY}"))
        self.assertEqual(plan.query_type, QueryType.INVESTIGATION_PATHS)
        self.assertEqual(plan.entity_id, ENTITY)

    def test_routes_temporal_question(self):
        plan = route_query(QueryRequest("Show the timeline of architecture decisions"))
        self.assertEqual(plan.query_type, QueryType.TEMPORAL_EVENTS)

    def test_defaults_to_lexical_evidence_search(self):
        plan = route_query(QueryRequest("Find the discussion about database migration"))
        self.assertEqual(plan.query_type, QueryType.EVIDENCE_SEARCH)

    def test_rejects_invalid_query_bounds_and_source(self):
        invalid = [
            QueryRequest(" "),
            QueryRequest("x" * 501),
            QueryRequest("valid", limit=0),
            QueryRequest("valid", limit=True),
            QueryRequest("valid", source_type="unknown"),
            QueryRequest("valid", entity_id="Person:1"),
            QueryRequest(f"question {ENTITY}", entity_id="entity:" + "b" * 64),
        ]
        for request in invalid:
            with self.subTest(request=request), self.assertRaises(ValueError):
                route_query(request)


class AnswerContractTests(unittest.TestCase):
    def setUp(self):
        self.evidence = EvidenceReference(
            evidence_id="ev-1",
            source_record_id="slack:123",
            source_uri="https://example.org/message/123",
            quote="We agreed to migrate the service.",
            verification="candidate_requires_semantic_review",
        )

    def test_accepts_claim_with_exact_source_backed_evidence(self):
        answer = GroundedAnswer(
            claims=(AnswerClaim("claim-1", "The team discussed migration.", ("ev-1",)),),
            evidence=(self.evidence,),
            coverage_gaps=("No deployment confirmation was found.",),
        )
        self.assertEqual(validate_grounded_answer(answer), answer)

    def test_rejects_uncited_claim_and_unknown_evidence(self):
        with self.assertRaises(ValueError):
            validate_grounded_answer(GroundedAnswer(
                claims=(AnswerClaim("claim-1", "Unsupported claim", ()),),
                evidence=(self.evidence,),
            ))
        with self.assertRaises(ValueError):
            validate_grounded_answer(GroundedAnswer(
                claims=(AnswerClaim("claim-1", "Claim", ("missing",)),),
                evidence=(self.evidence,),
            ))

    def test_rejects_missing_quote_or_source_provenance(self):
        bad_quote = EvidenceReference("ev-1", "slack:123", "https://example.org/1", " ", "review")
        with self.assertRaises(ValueError):
            validate_grounded_answer(GroundedAnswer((), (bad_quote,)))
        bad_source = EvidenceReference("ev-1", "", "https://example.org/1", "quote", "review")
        with self.assertRaises(ValueError):
            validate_grounded_answer(GroundedAnswer((), (bad_source,)))

    def test_rejects_duplicate_evidence_and_claim_ids(self):
        claim = AnswerClaim("claim-1", "Claim", ("ev-1",))
        with self.assertRaises(ValueError):
            validate_grounded_answer(GroundedAnswer((claim,), (self.evidence, self.evidence)))
        with self.assertRaises(ValueError):
            validate_grounded_answer(GroundedAnswer((claim, claim), (self.evidence,)))


if __name__ == "__main__":
    unittest.main()
