# Day 19 — Retrieval and evidence evaluation framework

## Goal

Introduce repeatable, deterministic evaluation for investigation retrieval,
temporal ordering and citation integrity. The evaluator is deliberately
separate from the production API: it scores recorded benchmark outputs and
does not silently call an LLM or claim that retrieval was executed.

## Implemented

- Added `app.evaluation` with per-case and aggregate benchmark evaluation.
- Retrieval metrics: precision, recall, F1 and mean reciprocal rank (MRR).
- Temporal ordering metric: pairwise order accuracy for evidence IDs present
  in both the expected and returned temporal sequences.
- Citation metrics: citation validity (citation IDs must exist in the
  retrieved evidence set) and claim citation coverage.
- Added validation for malformed cases, evidence ID lists and duplicate case
  IDs; empty retrieval and absent optional metrics are handled explicitly.
- Added unit tests for ranking, temporal reversal, citation errors, aggregate
  metrics and invalid input.

## Benchmark input

Provide a JSON file containing cases:

```json
{
  "cases": [
    {
      "id": "migration-2023",
      "expected_evidence_ids": ["evidence-1", "evidence-2"],
      "retrieved_evidence_ids": ["evidence-2", "evidence-1"],
      "expected_temporal_order": ["evidence-1", "evidence-2"],
      "retrieved_temporal_order": ["evidence-1", "evidence-2"],
      "claims": [
        {"text": "A claim supported by evidence", "citation_ids": ["evidence-1"]}
      ]
    }
  ]
}
```

The expected evidence IDs are the benchmark ground truth. Retrieved IDs and
claims are the output being evaluated; they must come from an actual
investigation run when reporting system performance. Do not use the same
hand-authored IDs as both ground truth and output and call that a retrieval
measurement.

## Run

From `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_evaluation.py -q
.\.venv\Scripts\python.exe -m app.evaluation --input ..\artifacts\evaluation\benchmark.json --output ..\artifacts\evaluation\report.json
```

The CLI prints the report and optionally writes it to the requested path.

## Interpretation and limitations

- Precision and recall are averaged per case (macro average); MRR is also
  averaged per case.
- Temporal order accuracy is computed over comparable pairs only. It is null
  when there are no comparable pairs.
- Citation validity checks ID membership, not whether a quote semantically
  entails a claim. Citation coverage measures the fraction of claims with at
  least one citation.
- The evaluator does not run the investigation endpoint, generate a benchmark
  dataset, or measure LLM extraction quality. Those require curated ground
  truth and actual captured outputs.
- Do not publish performance numbers until benchmark cases are independently
  labelled and actual system outputs have been captured.

## Verification

Run the focused test above, then the complete backend suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
