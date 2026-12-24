"""Kiểm thử cho `eval/` (chuẩn hóa, flatten `source_quote`, sinh dữ liệu & chấm PII)."""

from __future__ import annotations

from pathlib import Path

from thuky_eval.evaluate import evaluate_pii, flatten, normalize, score_doc
from thuky_eval.generate import generate_dataset


def test_normalize_and_flatten_source_quote_wrappers() -> None:
    assert normalize("1.250.000 đ") == "1250000"
    assert normalize("+84 908 412 739") == "0908412739"
    assert normalize("Ngày 05 tháng 04 năm 2026") == "2026-04-05"
    assert normalize("05/04/2026") == "2026-04-05"

    wrapped = {
        "seller": {"tax_code": {"value": "0316482910", "source_quote": "MST: 0316482910"}},
        "total": {"value": 5076000, "source_quote": "Tổng: 5.076.000"},
    }
    flat = flatten(wrapped)
    assert flat == {"seller.tax_code": "0316482910", "total": 5076000}

    score = score_doc(
        {"seller": {"tax_code": "0316482910"}, "total": 5076000},
        wrapped,
        "invoice-001",
        "invoice",
        "pdf",
    )
    assert score.correct == 2
    assert score.wrong == []


def test_generate_small_dataset_and_measure_pii_recall(tmp_path: Path) -> None:
    manifest = generate_dataset(tmp_path, n_invoices=2, n_contracts=2, seed=2026, image_every=0)
    assert len(manifest.docs) == 4
    pii_report = evaluate_pii(tmp_path, manifest.docs)
    assert pii_report["leaked"] == 0
    assert pii_report["recall"] == 1.0
