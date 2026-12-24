"""Sinh bộ hồ sơ giả: PDF có chữ, ảnh scan cho khoảng 1/3 hồ sơ, đáp án JSON và manifest."""

from __future__ import annotations

import argparse
import random
import shutil
import sys
from pathlib import Path

from thuky_eval import __version__
from thuky_eval.documents import build_contract, build_invoice
from thuky_eval.fakers import VnFaker
from thuky_eval.fonts import FontSet, find_fonts
from thuky_eval.render_image import render_images
from thuky_eval.render_pdf import render_pdf
from thuky_eval.schemas import DocType, Manifest, ManifestEntry

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data"
_GENERATED_SUBDIRS = ("pdf", "images", "truth")


def generate_dataset(
    out: Path,
    n_invoices: int = 20,
    n_contracts: int = 20,
    seed: int = 2026,
    image_every: int = 3,
    fonts: FontSet | None = None,
) -> Manifest:
    """Sinh dữ liệu vào `out`. Xen kẽ hóa đơn / hợp đồng để `--limit` lấy đủ cả hai loại."""
    fonts = fonts or find_fonts()
    out.mkdir(parents=True, exist_ok=True)
    for sub in _GENERATED_SUBDIRS:  # chỉ xóa các thư mục do chính script này sinh ra
        shutil.rmtree(out / sub, ignore_errors=True)
        (out / sub).mkdir()

    vf = VnFaker(seed)
    entries: list[ManifestEntry] = []
    order: list[tuple[DocType, int]] = []
    for i in range(1, max(n_invoices, n_contracts) + 1):
        if i <= n_invoices:
            order.append(("invoice", i))
        if i <= n_contracts:
            order.append(("contract", i))

    for k, (doc_type, seq) in enumerate(order):
        doc_id = f"{doc_type}-{seq:03d}"
        build = build_invoice if doc_type == "invoice" else build_contract
        truth, blocks = build(vf, doc_id, seq)

        pdf_rel = f"pdf/{doc_id}.pdf"
        render_pdf(blocks, out / pdf_rel, fonts, title=doc_id)
        images: list[str] = []
        if image_every > 0 and k % image_every == 0:
            image_rng = random.Random(f"{seed}-{doc_id}")
            paths = render_images(blocks, out / "images" / doc_id, fonts, image_rng)
            images = [p.relative_to(out).as_posix() for p in paths]

        truth_rel = f"truth/{doc_id}.json"
        (out / truth_rel).write_text(
            truth.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        entries.append(ManifestEntry(doc_id=doc_id, doc_type=doc_type, pdf=pdf_rel,
                                     images=images, truth=truth_rel))

    manifest = Manifest(generator_version=__version__, seed=seed, docs=entries)
    (out / "manifest.json").write_text(manifest.model_dump_json(indent=2) + "\n",
                                       encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Sinh bộ hồ sơ giả có đáp án cho ThưKý")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--invoices", type=int, default=20)
    parser.add_argument("--contracts", type=int, default=20)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--image-every", type=int, default=3,
                        help="cứ N hồ sơ thì xuất thêm 1 bộ ảnh scan (0 = không xuất ảnh)")
    args = parser.parse_args(argv)

    manifest = generate_dataset(args.out, args.invoices, args.contracts, args.seed,
                                args.image_every)
    with_images = sum(1 for d in manifest.docs if d.images)
    pii_total = 0
    for doc in manifest.docs:
        text = (args.out / doc.truth).read_text(encoding="utf-8")
        pii_total += text.count('"kind"')
    print(
        f"Đã sinh {len(manifest.docs)} hồ sơ ({args.invoices} hóa đơn, {args.contracts} hợp đồng), "
        f"{with_images} hồ sơ có ảnh scan, {pii_total} giá trị PII cần che → {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
