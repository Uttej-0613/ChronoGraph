import pytest

from app.evaluation import evaluate_benchmark, evaluate_case


def test_retrieval_metrics_and_rank():
    result = evaluate_case({
        "id": "migration-2023",
        "expected_evidence_ids": ["e1", "e2"],
        "retrieved_evidence_ids": ["noise", "e2", "e1"],
    })
    assert result["retrieval"] == {
        "expected_count": 2,
        "retrieved_count": 3,
        "relevant_retrieved": 2,
        "precision": 0.6667,
        "recall": 1.0,
        "f1": 0.8,
        "reciprocal_rank": 0.5,
    }


def test_temporal_order_and_citations():
    result = evaluate_case({
        "id": "timeline",
        "expected_evidence_ids": ["e1", "e2"],
        "retrieved_evidence_ids": ["e1", "e2"],
        "expected_temporal_order": ["e1", "e2"],
        "retrieved_temporal_order": ["e1", "e2"],
        "claims": [
            {"text": "Supported claim", "citation_ids": ["e1"]},
            {"text": "Unsupported citation", "citation_ids": ["missing"]},
            {"text": "No citation", "citation_ids": []},
        ],
    })
    assert result["temporal_order_accuracy"] == 1.0
    assert result["citations"]["validity"] == 0.5
    assert result["citations"]["coverage"] == pytest.approx(2 / 3)


def test_temporal_reversal_is_detected():
    result = evaluate_case({
        "id": "reversed",
        "expected_evidence_ids": ["e1", "e2"],
        "retrieved_evidence_ids": ["e2", "e1"],
        "expected_temporal_order": ["e1", "e2"],
        "retrieved_temporal_order": ["e2", "e1"],
    })
    assert result["temporal_order_accuracy"] == 0.0


def test_empty_retrieval_and_no_claims_are_safe():
    result = evaluate_case({
        "id": "empty",
        "expected_evidence_ids": ["e1"],
        "retrieved_evidence_ids": [],
    })
    assert result["retrieval"]["precision"] == 0.0
    assert result["retrieval"]["recall"] == 0.0
    assert result["temporal_order_accuracy"] is None
    assert result["citations"]["coverage"] is None


def test_benchmark_aggregates_cases():
    report = evaluate_benchmark({"cases": [
        {"id": "a", "expected_evidence_ids": ["e1"], "retrieved_evidence_ids": ["e1"]},
        {"id": "b", "expected_evidence_ids": ["e2"], "retrieved_evidence_ids": ["noise"]},
    ]})
    assert report["case_count"] == 2
    assert report["metrics"]["recall"] == 0.5
    assert report["metrics"]["mrr"] == 0.5
    assert report["schema_version"] == 1


@pytest.mark.parametrize("payload", [
    [],
    {"cases": []},
    {"cases": [{"id": "duplicate", "expected_evidence_ids": ["e"], "retrieved_evidence_ids": []},
               {"id": "duplicate", "expected_evidence_ids": ["e"], "retrieved_evidence_ids": []}]},
])
def test_invalid_benchmarks_are_rejected(payload):
    with pytest.raises(ValueError):
        evaluate_benchmark(payload)


def test_invalid_evidence_id_list_is_rejected():
    with pytest.raises(ValueError):
        evaluate_case({
            "id": "bad",
            "expected_evidence_ids": "e1",
            "retrieved_evidence_ids": [],
        })
