"""Tác vụ dòng lệnh gọn cho ThưKý.

Chạy từ thư mục gốc repo:
  uv run python -m tasks data      # sinh bộ 40 hồ sơ giả có đáp án (PDF + 14 bộ ảnh scan)
  uv run python -m tasks pii       # đo PII recall thực tế của pii_guard trên 40 PDF giả
  uv run python -m tasks baseline  # chạy trích xuất trên 40 PDF (+ ảnh scan nếu có OCR) & chấm
  uv run python -m tasks eval      # chấm độ chính xác trích xuất + PII recall
  uv run python -m tasks api       # bật FastAPI backend tại http://127.0.0.1:8000 (SQLite)
  uv run python -m tasks check     # chạy ruff + mypy (toàn repo) + pytest
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _run(cmd: list[str]) -> int:
    print(f"$ {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=ROOT)


def cmd_data(extra: list[str]) -> int:
    return _run([sys.executable, str(ROOT / "eval" / "generate.py"), *extra])


def cmd_pii(extra: list[str]) -> int:
    return _run([sys.executable, str(ROOT / "eval" / "run_eval.py"), "--pii-only", *extra])


def cmd_baseline(extra: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tasks baseline")
    parser.add_argument("--data", type=Path, default=ROOT / "eval" / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "predictions" / "baseline")
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--mode", choices=("auto", "rule", "llm"), default="rule")
    parser.add_argument("--with-images", action="store_true", help="chạy cả OCR cục bộ trên ảnh")
    parser.add_argument("--fail-under", type=float, default=0.95)
    parser.add_argument("--pii-fail-under", type=float, default=0.99)
    args = parser.parse_args(extra)

    from pypdf import PdfReader
    from thuky_api.config import load_dotenv
    from thuky_api.extract import extract_document
    from thuky_api.ingest import ingest_image_pages, ocr_available
    from thuky_eval.schemas import Manifest

    load_dotenv()

    manifest_path = args.data / "manifest.json"
    if not manifest_path.exists():
        print(f"Chưa có {manifest_path}. Chạy `uv run python -m tasks data` trước.")
        return 1

    manifest = Manifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    run_ocr = args.with_images and ocr_available()
    if args.with_images and not run_ocr:
        print("Cảnh báo: chưa cài rapidocr/onnxruntime nên bỏ qua phần ảnh scan.")

    for entry in manifest.docs:
        reader = PdfReader(str(args.data / entry.pdf))
        raw_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        outcome = extract_document(raw_text, mode=args.mode)
        pred_path = args.out / f"{entry.doc_id}.json"
        pred_path.write_text(
            json.dumps(
                {"doc_id": entry.doc_id, "fields": outcome.fields},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        if run_ocr and entry.images:
            page_bytes = [(args.data / img_rel).read_bytes() for img_rel in entry.images]
            ingested = ingest_image_pages(page_bytes)
            img_outcome = extract_document(ingested.text, mode=args.mode)
            img_pred_path = args.out / f"{entry.doc_id}.image.json"
            img_pred_path.write_text(
                json.dumps(
                    {"doc_id": entry.doc_id, "fields": img_outcome.fields},
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

    eval_cmd = [
        sys.executable,
        str(ROOT / "eval" / "run_eval.py"),
        "--data",
        str(args.data),
        "--predictions",
        str(args.out),
        "--run",
        "baseline",
        "--fail-under",
        str(args.fail_under),
        "--pii-fail-under",
        str(args.pii_fail_under),
    ]
    if args.report is not None:
        eval_cmd.extend(["--report", str(args.report)])
    return _run(eval_cmd)


def cmd_eval(extra: list[str]) -> int:
    return _run([sys.executable, str(ROOT / "eval" / "run_eval.py"), *extra])


def cmd_api(extra: list[str]) -> int:
    env = dict(os.environ)
    env.setdefault("THUKY_DB_PATH", str(ROOT / ".thuky_data" / "thuky.db"))
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "thuky_api.main:app",
        "--reload",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
        *extra,
    ]
    print(f"$ THUKY_DB_PATH={env['THUKY_DB_PATH']} {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=ROOT, env=env)


def cmd_check(_extra: list[str]) -> int:
    for cmd in (
        [sys.executable, "-m", "ruff", "check", "."],
        [sys.executable, "-m", "mypy"],
        [sys.executable, "-m", "pytest"],
    ):
        rc = _run(cmd)
        if rc != 0:
            return rc
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m tasks", description="Tác vụ dev của ThưKý")
    parser.add_argument("task", choices=("data", "pii", "baseline", "eval", "api", "check"))
    args, extra = parser.parse_known_args(argv)
    handlers = {
        "data": cmd_data,
        "pii": cmd_pii,
        "baseline": cmd_baseline,
        "eval": cmd_eval,
        "api": cmd_api,
        "check": cmd_check,
    }
    return handlers[args.task](extra)


if __name__ == "__main__":
    raise SystemExit(main())
