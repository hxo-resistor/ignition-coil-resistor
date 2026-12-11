#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bombard.py — 露脸模式（Face-Time Mode）：极短卡片 + 产品图 + 精准标签，轮番刷存在感。

工业元器件不做长文营销，只刷脸：型号 + 核心参数 + 一句话拿样 + 联系方式，配产品实拍图。
成本极低（不调 LLM、不写长文），每天早/中/晚各发一张不同型号（轮换）。

用法：
    python tools/bombard.py --dry-run                 # 预览今天要发的卡片（中英）
    python tools/bombard.py --slot morning|noon|evening   # 发对应时段（Buffer → LinkedIn + X）
    python tools/bombard.py --all                     # 一次性发全部型号（测试/补发）

轮换状态 work/card_rotation.json（按日重置，round-robin 依次发不同型号）。
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content_factory  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

REPO = Path(__file__).resolve().parent.parent
WORK = REPO / "work"
N8N = WORK / "n8n"
ROTATE = WORK / "card_rotation.json"
CN_LOG = WORK / "face_time_cn.log"
PY = sys.executable


def log(msg):
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def _load_rotation():
    if ROTATE.exists():
        try:
            return json.loads(ROTATE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"date": "", "index": 0}


def _save_rotation(d):
    ROTATE.parent.mkdir(parents=True, exist_ok=True)
    ROTATE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def next_product():
    """round-robin：今天内依次轮换不同型号，跨天从 0 开始。"""
    roster = list(content_factory.PRODUCT_CARD.keys())
    st = _load_rotation()
    today = dt.date.today().isoformat()
    if st.get("date") != today:
        st = {"date": today, "index": 0}
    idx = st["index"] % len(roster)
    st["index"] = idx + 1
    _save_rotation(st)
    return roster[idx]


def _post_buffer(text, images):
    cmd = [PY, str(N8N / "n4_buffer.py"), "--title", "HXO Resistor",
           "--text", text, "--image", ",".join(images)]
    r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=120)
    return r.returncode, r.stdout or "", r.stderr or ""


def _log_cn(card):
    line = (f"[{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]\n"
            f"{card['text']}\n图片: {card['image']}\n" + "-" * 50)
    CN_LOG.parent.mkdir(parents=True, exist_ok=True)
    with CN_LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def run(slot=None, dry_run=False, all_models=False):
    en_roster = content_factory.build_card_roster("en")
    cn_roster = content_factory.build_card_roster("cn")
    cn_map = {c["product"]: c for c in cn_roster}

    if all_models:
        picks = list(en_roster)
    else:
        p = next_product()
        picks = [c for c in en_roster if c["product"] == p]

    log(f"[露脸模式] 时段={slot or '手动'}  张数={len(picks)}  dry-run={dry_run}")
    for card in picks:
        cn = cn_map[card["product"]]
        print("=" * 60)
        print(card["text"])
        for u in card["images"]:
            print(f"图片: {u}")
        print("-" * 60)
        print("[内贸中文卡片]")
        print(cn["text"])
        for u in cn["images"]:
            print(f"图片: {u}")
        print("=" * 60)

        _log_cn(cn)  # 内贸卡片排队（供微信公众号/1688/朋友圈素材）

        if dry_run:
            log(f"[dry-run] {card['model_en']} 未实际发布（海外 Buffer）")
            continue
        rc, out, err = _post_buffer(card["text"], card["images"])
        if out.strip():
            print(out)
        if err.strip():
            print(err, file=sys.stderr)
        log(f"[海外 Buffer] {card['model_en']} 发布{'成功' if rc == 0 else '失败'} rc={rc}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="露脸模式：极短卡片刷存在感")
    ap.add_argument("--slot", default="", choices=["", "morning", "noon", "evening"],
                    help="时段（仅标记，morning/noon/evening）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--all", action="store_true", help="一次性发全部型号")
    args = ap.parse_args()
    return run(slot=args.slot, dry_run=args.dry_run, all_models=args.all)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        print(f"[致命错误] {e}", file=sys.stderr, flush=True)
        sys.exit(1)
