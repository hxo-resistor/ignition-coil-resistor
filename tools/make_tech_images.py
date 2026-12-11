#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_tech_images.py — 从本地 PDF 截取「尺寸图」和「认证页」转成 PNG。

把每个产品线的关键尺寸/结构页 + 认证文件渲染成图片，供露脸发帖必带：
    - images/tech/{product}_dimensions.png   各型号尺寸/结构图
    - images/tech/certifications.png         认证页（RoHS/REACH/AEC-Q200 等，全产品共用）

依赖：pymupdf（fitz）。用法：
    python tools/make_tech_images.py           # 渲染全部
    python tools/make_tech_images.py --dry-run
"""
import argparse
import sys
from pathlib import Path

try:
    import fitz  # pymupdf
except ImportError:
    print("缺少 pymupdf，请先 `pip install pymupdf`", file=sys.stderr)
    sys.exit(2)

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "images" / "tech"

# 每个型号：数据源 PDF + 尺寸/结构页（1-based 页码）
DIMENSION_PAGES = {
    "IG-C": ("IG-C_Datasheet.pdf", 2),
    "IG-F": ("IG-F_Datasheet.pdf", 3),
    "IG-S": ("IG-S_Datasheet.pdf", 5),
    "RXF": ("RXF_Datasheet.pdf", 3),
    "HVW": ("Product_Catalog.pdf", 2),
}
CERT_PAGE = ("Certifications.pdf", 1)
ZOOM = 2.0


def render(pdf_name, page_no, out_name):
    doc = fitz.open(str(REPO / pdf_name))
    page = doc[page_no - 1]
    mat = fitz.Matrix(ZOOM, ZOOM)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    out = OUT_DIR / out_name
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pix.save(str(out))
    doc.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.dry_run:
        for p, (pdf, pg) in DIMENSION_PAGES.items():
            print(f"  {p}: {pdf} 第{pg}页 -> images/tech/{p}_dimensions.png")
        print(f"  认证: {CERT_PAGE[0]} 第{CERT_PAGE[1]}页 -> images/tech/certifications.png")
        return 0

    for p, (pdf, pg) in DIMENSION_PAGES.items():
        out = render(pdf, pg, f"{p}_dimensions.png")
        print(f"  ✓ {out.relative_to(REPO)}  ({out.stat().st_size // 1024} KB)")
    cert = render(*CERT_PAGE, "certifications.png")
    print(f"  ✓ {cert.relative_to(REPO)}  ({cert.stat().st_size // 1024} KB)")
    print("完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
