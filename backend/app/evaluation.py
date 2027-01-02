"""Deterministic benchmark metrics for retrieval and evidence citations.

The evaluator consumes recorded benchmark outputs; it never calls an LLM or
changes production retrieval behavior. This keeps metric computation
reproducible and makes unsupported claims visible.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _unique_strings(value: Any, field: str, *, required: bool = True) -> list[str]:
    if value is None and not required:
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise ValueError(f"{field} must be a list of non-empty strings")
    return list(dict.fromkeys(value))


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one case with stable, dependency-free retrieval/citation metrics."""
    if not isinstance(case, dict):
        raise ValueError("each benchmark case must be an object")
    case_id = case.get("id")
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("case id must be a non-empty string")

    expected = _unique_strings(case.get("expected_evidence_ids"), "expected_evidence_ids")
    retrieved = _unique_strings(case.get("retrieved_evidence_ids"), "retrieved_evidence_ids")
    expected_set = set(expected)
    hits = [item for item in retrieved if item in expected_set]
    precision = _ratio(len(hits), len(retrieved))
    recall = _ratio(len(hits), len(expected))
    f1 = _ratio(2 * precision * recall, precision + recall)

    reciprocal_rank = 0.0
    for rank, evidence_id in enumerate(retrieved, start=1):
        if evidence_id in expected_set:
            reciprocal_rank = 1.0 / rank
            break

    expected_order = _unique_strings(case.get("expected_temporal_order"), "expected_temporal_order", required=False)
    retrieved_order = _unique_strings(case.get("retrieved_temporal_order"), "retrieved_temporal_order", required=False)
    expected_positions = {item: index for index, item in enumerate(expected_order)}
    comparable = [
        (left, right)
        for index, left in enumerate(retrieved_order)
        for right in retrieved_order[index + 1:]
        if left in expected_positions and right in expected_positions
    ]
    correct_pairs = sum(expected_positions[left] < expected_positions[right] for left, right in comparable)
    temporal_accuracy = _ratio(correct_pairs, len(comparable)) if comparable else None

    claims = case.get("claims", [])
    if not isinstance(claims, list):
        raise ValueError("claims must be a list")
    citation_total = 0
    citation_valid = 0
    cited_claims = 0
    for claim in claims:
        if not isinstance(claim, dict):
            raise ValueError("each claim must be an object")
        citation_ids = _unique_strings(claim.get("citation_ids", []), "claim.citation_ids", required=False)
        if citation_ids:
            cited_claims += 1
        citation_total += len(citation_ids)
        citation_valid += sum(item in set(retrieved) for item in citation_ids)

    citation_validity = _ratio(citation_valid, citation_total) if citation_total else None
    citation_coverage = _ratio(cited_claims, len(claims)) if claims else None

    return {
        "id": case_id,
        "retrieval": {
            "expected_count": len(expected),
            "retrieved_count": len(retrieved),
            "relevant_retrieved": len(hits),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "reciprocal_rank": round(reciprocal_rank, 4),
        },
        "temporal_order_accuracy": round(temporal_accuracy, 4) if temporal_accuracy is not None else None,
        "citations": {
            "claim_count": len(claims),
            "cited_claim_count": cited_claims,
            "citation_count": citation_total,
            "valid_citation_count": citation_valid,
            "validity": round(citation_validity, 4) if citation_validity is not None else None,
            "coverage": round(citation_coverage, 4) if citation_coverage is not None else None,
        },
    }


def evaluate_benchmark(payload: Any) -> dict[str, Any]:
    """Evaluate a JSON object containing cases, or a list of case objects."""
    cases = payload.get("cases") if isinstance(payload, dict) else payload
    if not isinstance(cases, list) or not cases:
        raise ValueError("benchmark must contain a non-empty cases list")
    results = [evaluate_case(case) for case in cases]
    if len({item["id"] for item in results}) != len(results):
        raise ValueError("benchmark case IDs must be unique")

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    retrieval = [item["retrieval"] for item in results]
    temporal = [item["temporal_order_accuracy"] for item in results if item["temporal_order_accuracy"] is not None]
    citation_validity = [item["citations"]["validity"] for item in results if item["citations"]["validity"] is not None]
    citation_coverage = [item["citations"]["coverage"] for item in results if item["citations"]["coverage"] is not None]
    return {
        "schema_version": 1,
        "case_count": len(results),
        "metrics": {
            "precision": mean([item["precision"] for item in retrieval]),
            "recall": mean([item["recall"] for item in retrieval]),
            "f1": mean([item["f1"] for item in retrieval]),
            "mrr": mean([item["reciprocal_rank"] for item in retrieval]),
            "temporal_order_accuracy": mean(temporal),
            "citation_validity": mean(citation_validity),
            "citation_coverage": mean(citation_coverage),
        },
        "cases": results,
        "limitations": [
            "Metrics are computed from supplied expected and retrieved IDs; the evaluator does not execute retrieval.",
            "Citation validity checks membership in retrieved evidence, not semantic entailment.",
            "Temporal order is scored only for pairs present in both supplied sequences.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="JSON benchmark cases")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        report = evaluate_benchmark(payload)
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.exit(1, f"Evaluation failed: {type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    main()
