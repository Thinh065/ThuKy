"""Chấm điểm trích xuất: so dự đoán với đáp án theo từng trường, sau khi chuẩn hóa.

Dự đoán nằm ở `<predictions>/<doc_id>.json` (đầu vào PDF) và `<doc_id>.image.json` (đầu vào ảnh),
dạng `{"fields": {...}}` cùng hình dạng với đáp án. Mỗi trường có thể là giá trị trần, hoặc
`{"value": ..., "source_quote": ...}` (định dạng tuần 1). Hồ sơ không có file dự đoán = 0 điểm.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pii_guard import mask_text
from pypdf import PdfReader

from thuky_eval.schemas import Manifest, ManifestEntry

DEFAULT_DATA = Path(__file__).resolve().parents[1] / "data"
DEFAULT_PREDICTIONS = Path(__file__).resolve().parents[1] / "predictions"
DEFAULT_REPORTS = Path(__file__).resolve().parents[1] / "reports"

_NUMBER = re.compile(r"[\d.,\s]+(đ|đồng|vnđ|vnd)?", re.IGNORECASE)
_DMY = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})")
_WORDS_DATE = re.compile(r"ngày (\d{1,2}) tháng (\d{1,2}) năm (\d{4})", re.IGNORECASE)


def normalize(value: Any) -> str | None:
    """Chuẩn hóa giá trị để so sánh: số bỏ ngăn cách, ngày YYYY-MM-DD, chữ thường."""
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return str(int(value)) if float(value).is_integer() else str(value)
    text = unicodedata.normalize("NFC", str(value)).strip()
    if not text:
        return None
    if text.startswith("+84"):
        text = "0" + text[3:]
    if _NUMBER.fullmatch(text) and any(c.isdigit() for c in text):
        return "".join(c for c in text if c.isdigit())
    match = _DMY.fullmatch(text) or _WORDS_DATE.fullmatch(text)
    if match:
        day, month, year = (int(g) for g in match.groups())
        return f"{year:04d}-{month:02d}-{day:02d}"
    text = re.sub(r"\s+", " ", text).casefold()
    return text.strip(" .,;:")


def _is_leaf_wrapper(value: Any) -> bool:
    return isinstance(value, dict) and "value" in value and "source_quote" in value


def flatten(obj: Any, prefix: str = "") -> dict[str, Any]:
    """Trải phẳng dict/list lồng nhau về dạng `seller.tax_code`, `items.0.amount`."""
    if _is_leaf_wrapper(obj):
        return {prefix: obj["value"]}
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for key, value in obj.items():
            out.update(flatten(value, f"{prefix}.{key}" if prefix else str(key)))
        return out
    if isinstance(obj, list):
        out = {}
        for index, value in enumerate(obj):
            out.update(flatten(value, f"{prefix}.{index}" if prefix else str(index)))
        return out
    return {prefix: obj}


@dataclass
class DocScore:
    doc_id: str
    doc_type: str
    source: str  # "pdf" | "image"
    predicted: bool
    total: int
    correct: int
    wrong: list[str] = field(default_factory=list)


def score_doc(truth_fields: dict[str, Any], predicted_fields: dict[str, Any] | None,
              doc_id: str, doc_type: str, source: str) -> DocScore:
    truth_flat = flatten(truth_fields)
    if predicted_fields is None:
        return DocScore(doc_id, doc_type, source, False, len(truth_flat), 0, sorted(truth_flat))
    pred_flat = flatten(predicted_fields)
    wrong = [path for path, expected in truth_flat.items()
             if normalize(pred_flat.get(path)) != normalize(expected)]
    return DocScore(doc_id, doc_type, source, True, len(truth_flat),
                    len(truth_flat) - len(wrong), sorted(wrong))


def _load_prediction(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    fields = data.get("fields", data)
    return fields if isinstance(fields, dict) else None


def _summary(scores: list[DocScore]) -> dict[str, Any]:
    total = sum(s.total for s in scores)
    correct = sum(s.correct for s in scores)
    return {
        "docs": len(scores),
        "predicted": sum(1 for s in scores if s.predicted),
        "fields_total": total,
        "fields_correct": correct,
        "accuracy": round(correct / total, 4) if total else 0.0,
    }


def _extract_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def evaluate_pii(data_dir: Path, docs: list[ManifestEntry]) -> dict[str, Any]:
    """Đo recall che PII của `pii_guard` trên văn bản trích trực tiếp từ PDF."""
    total = 0
    masked = 0
    by_kind: dict[str, dict[str, int]] = {}
    leaks: list[dict[str, str]] = []

    for doc in docs:
        truth_raw = json.loads((data_dir / doc.truth).read_text(encoding="utf-8"))
        spans = truth_raw.get("pii", [])
        pdf_text = _extract_pdf_text(data_dir / doc.pdf)
        res = mask_text(pdf_text)

        for span in spans:
            kind = str(span["kind"])
            value = str(span["value"])
            total += 1
            bucket = by_kind.setdefault(kind, {"total": 0, "masked": 0})
            bucket["total"] += 1
            if res.leaked([value]):
                leaks.append({"doc_id": doc.doc_id, "kind": kind, "value": value})
            else:
                masked += 1
                bucket["masked"] += 1

    kind_summary = {
        kind: {
            "total": stat["total"],
            "masked": stat["masked"],
            "recall": round(stat["masked"] / stat["total"], 4) if stat["total"] else 1.0,
        }
        for kind, stat in sorted(by_kind.items())
    }
    return {
        "status": "measured",
        "docs": len(docs),
        "total": total,
        "masked": masked,
        "leaked": len(leaks),
        "recall": round(masked / total, 4) if total else 1.0,
        "by_kind": kind_summary,
        "leaks": leaks,
    }


def evaluate(data_dir: Path, predictions_dir: Path, limit: int | None = None) -> dict[str, Any]:
    manifest_path = data_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Chưa có {manifest_path}. Sinh dữ liệu trước: uv run python -m tasks data"
        )
    manifest = Manifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    docs = manifest.docs[:limit] if limit else manifest.docs

    scores: list[DocScore] = []
    for doc in docs:
        truth = json.loads((data_dir / doc.truth).read_text(encoding="utf-8"))["fields"]
        pred = _load_prediction(predictions_dir / f"{doc.doc_id}.json")
        scores.append(score_doc(truth, pred, doc.doc_id, doc.doc_type, "pdf"))
        if doc.images:
            pred_img = _load_prediction(predictions_dir / f"{doc.doc_id}.image.json")
            scores.append(score_doc(truth, pred_img, doc.doc_id, doc.doc_type, "image"))

    groups: dict[str, list[DocScore]] = {}
    for s in scores:
        groups.setdefault(f"{s.source}/{s.doc_type}", []).append(s)
        groups.setdefault(s.source, []).append(s)
    return {
        "dataset": str(data_dir),
        "predictions": str(predictions_dir),
        "seed": manifest.seed,
        "limit": limit,
        "summary": {name: _summary(group) for name, group in sorted(groups.items())},
        "pii": evaluate_pii(data_dir, docs),
        "docs": [s.__dict__ for s in scores],
    }


def _print_pii_report(pii: dict[str, Any]) -> None:
    print(
        f"PII Guard recall: {pii['masked']}/{pii['total']} ({pii['recall']:.1%}) "
        f"trên {pii['docs']} PDF · rò rỉ={pii['leaked']}"
    )
    for kind, stat in pii["by_kind"].items():
        ratio = f"{stat['masked']}/{stat['total']}"
        print(f"  {kind:<10}{ratio:>12}{stat['recall']:>10.1%}")
    if pii["leaks"]:
        print("Mẫu bị sót (tối đa 10):")
        for item in pii["leaks"][:10]:
            print(f"  - {item['doc_id']} [{item['kind']}]: {item['value']}")


def _print_report(report: dict[str, Any], run: str, pii_only: bool = False) -> None:
    print(f"ThưKý eval · run={run} · limit={report['limit']} · seed={report['seed']}")
    if not pii_only:
        header = (
            f"{'nhóm':<18}{'hồ sơ':>7}{'có dự đoán':>12}"
            f"{'đúng/tổng trường':>20}{'chính xác':>12}"
        )
        print(header)
        for name, s in report["summary"].items():
            ratio = f"{s['fields_correct']}/{s['fields_total']}"
            print(f"{name:<18}{s['docs']:>7}{s['predicted']:>12}{ratio:>20}{s['accuracy']:>11.1%}")
    if report["pii"].get("status") == "measured":
        _print_pii_report(report["pii"])


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chấm điểm trích xuất của ThưKý trên bộ hồ sơ giả")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument(
        "--run",
        default="baseline",
        help="tên lần chạy = thư mục con trong predictions/",
    )
    parser.add_argument("--predictions", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=None, help="chỉ chấm N hồ sơ đầu (CI smoke)")
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--pii-only", action="store_true", help="chỉ in & chấm cổng PII recall")
    parser.add_argument("--fail-under", type=float, default=None,
                        help="thoát mã 1 nếu độ chính xác PDF thấp hơn ngưỡng (0..1)")
    parser.add_argument("--pii-fail-under", type=float, default=None,
                        help="thoát mã 1 nếu PII recall thấp hơn ngưỡng (0..1)")
    args = parser.parse_args(argv)

    predictions = args.predictions or DEFAULT_PREDICTIONS / args.run
    report = evaluate(args.data, predictions, args.limit)
    _print_report(report, args.run, pii_only=args.pii_only)
    report_name = "pii" if args.pii_only else args.run
    report_path = args.report or DEFAULT_REPORTS / f"{report_name}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"Báo cáo: {report_path}")

    pii_recall = float(report["pii"].get("recall", 0.0))
    if args.pii_fail_under is not None and pii_recall < args.pii_fail_under:
        print(f"FAIL: PII recall {pii_recall:.1%} < ngưỡng {args.pii_fail_under:.1%}")
        return 1

    if not args.pii_only:
        pdf_accuracy = report["summary"].get("pdf", {}).get("accuracy", 0.0)
        if args.fail_under is not None and pdf_accuracy < args.fail_under:
            print(f"FAIL: độ chính xác PDF {pdf_accuracy:.1%} < ngưỡng {args.fail_under:.1%}")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
