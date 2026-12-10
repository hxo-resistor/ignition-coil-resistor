#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""self_evolve.py — 每日发帖前的本地自进化（省钱版）

每天发帖前调用一次，纯本地日志分析（不花钱）+ 一次极小 API 调用（≤0.1 元）：
    1. 读本地日志（optimization_state / published_manifest / published_links），
       找出哪个内容类型效果分高、哪些关键词最近高频出现；
    2. 用一次极小的 deepseek-chat 调用，把这些统计压缩成一句「今日提示词调优 hint」；
    3. 落盘 work/evolve_state.json（gitignored），供 translate/生成链路注入；
    4. 无 key / 调用失败时自动回退到确定性的免费 hint，绝不报错、绝不重试。

硬约束（用户指令）：
    - 模型锁死 deepseek-chat（translate.chat 已硬编码，本脚本不传模型名）；
    - 单次调用经 token_guard 硬闸（默认 0.1 元上限），超限直接退出，不循环。

用法：
    python tools/self_evolve.py --dry-run     # 只做本地分析 + 免费 fallback，不调 API
    python tools/self_evolve.py --force       # 强制今天再进化一次
    python tools/self_evolve.py --review      # 打印当前进化状态
"""
import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content_factory  # noqa: E402
import translate  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

REPO = Path(__file__).resolve().parent.parent
WORK = REPO / "work"
STATE = WORK / "evolve_state.json"
OPT_STATE = WORK / "optimization_state.json"
MANIFEST = WORK / "published_manifest.json"

LOOKBACK_DAYS = 7

SYSTEM = (
    "You distill raw content-performance stats into ONE concise English style directive "
    "for an engineer-to-engineer B2B power-resistor marketing writer. "
    "Output only the directive, no preamble, no quotes, no bullet list."
)


# ---------------------------------------------------------------------------
# 纯本地读取（不花钱）
# ---------------------------------------------------------------------------
def _load_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def ctype_weights() -> dict:
    return _load_json(OPT_STATE, {}).get("weights", {})


def recent_history(days=LOOKBACK_DAYS):
    """最近 N 天的效果反馈记录（[{ctype, outcome, ts}]）。"""
    hist = _load_json(OPT_STATE, {}).get("history", [])
    cutoff = dt.datetime.now() - dt.timedelta(days=days)
    out = []
    for h in hist:
        try:
            ts = dt.datetime.fromisoformat(h.get("ts", ""))
        except Exception:
            continue
        if ts >= cutoff:
            out.append(h)
    return out


def recent_published_slugs(days=LOOKBACK_DAYS):
    """最近 N 天发布的 slug 列表（按发布时间）。"""
    data = _load_json(MANIFEST, {})
    pubs = data.get("published", []) if isinstance(data, dict) else []
    cutoff = dt.datetime.now() - dt.timedelta(days=days)
    out = []
    for p in pubs:
        slug = p.get("slug")
        if not slug:
            continue
        try:
            ts = dt.datetime.strptime(p.get("published_at", ""), "%Y-%m-%d %H:%M:%S")
        except Exception:
            continue
        if ts >= cutoff:
            out.append(slug)
    return out


def _kw_tokens(kw):
    if not kw:
        return []
    return [w for w in re.split(r"[,\s，、/]+", str(kw)) if w]


def keyword_stats(days=LOOKBACK_DAYS):
    """按内容类型效果分加权统计近期关键词频次。返回 (hot_words, cold_words)。"""
    weights = ctype_weights()
    counter = Counter()
    for slug in recent_published_slugs(days):
        spec = content_factory.spec_by_slug(slug)
        if not spec:
            continue
        w = weights.get(spec.get("ctype", ""), {}).get("score", 0.5)
        for tok in _kw_tokens(spec.get("kw")):
            counter[tok] += w
    ranked = [w for w, _ in counter.most_common()]
    hot = ranked[:8]
    cold = [w for w in ranked[-3:] if w not in hot] if len(ranked) > 8 else []
    return hot, cold


def analyze():
    """本地统计 → 摘要 dict（不调 API）。"""
    weights = ctype_weights()
    ranking = sorted(
        [{"ctype": k, "n": v.get("n", 0), "score": v.get("score", 0.5)}
         for k, v in weights.items() if v.get("n", 0) > 0],
        key=lambda x: x["score"], reverse=True,
    )
    best = ranking[0] if ranking else None
    worst = ranking[-1] if ranking else None
    hot, cold = keyword_stats()
    return {"ranking": ranking, "best": best, "worst": worst, "hot": hot, "cold": cold}


def _summary(a) -> str:
    lines = ["Content-type performance (score 0~1, n=sample):"]
    if a["ranking"]:
        for r in a["ranking"]:
            lines.append(f"- {r['ctype']}: score={r['score']} n={r['n']}")
    else:
        lines.append("- (no feedback data yet)")
    if a["best"]:
        lines.append(f"Best type: {a['best']['ctype']}")
    if a["hot"]:
        lines.append("Recent hot keywords: " + ", ".join(a["hot"]))
    if a["cold"]:
        lines.append("Declining keywords: " + ", ".join(a["cold"]))
    return "\n".join(lines)


def _fallback_hint(a) -> str:
    """免费的确定性 fallback（无 key / 调用失败时）。"""
    if a["best"]:
        ctype = a["best"]["ctype"]
        hints = {
            "compare": "Prioritize data comparison, measured curves, and parameter tables.",
            "certification": "Prioritize certification standards, test items, and compliance credentials.",
            "pain": "Open from a real failure/pain point: state the problem first, then the solution.",
            "selection": "Prioritize selection formulas, decision trees, and comparison tables.",
        }
        base = hints.get(ctype, f"Favor the {ctype} angle.")
    else:
        base = "Maintain the standard engineer-to-engineer, data-driven style."
    if a["hot"]:
        base += f" Weave in these trending terms: {', '.join(a['hot'][:5])}."
    return base


def _llm_hint(a) -> str:
    """一次极小 API 调用：把统计摘要压成一句英文调优 hint。"""
    if not translate.is_configured():
        return ""
    prompt = _summary(a) + "\n\nWrite one directive (<=45 words) telling the writer what angle "
    prompt += "and keywords to emphasize in today's post."
    try:
        out = translate.chat(SYSTEM, prompt, temperature=0.2)
        return out.strip()
    except Exception as e:
        print(f"[self_evolve] LLM 调用失败，回退免费 hint：{e}", file=sys.stderr, flush=True)
        return ""


def evolve(dry_run=False, force=False):
    """主入口：本地分析 → (可选)一次极小 API 调用 → 落盘。返回状态 dict。"""
    now = dt.datetime.now()
    existing = _load_json(STATE, {})
    if not force and not dry_run and existing.get("date") == now.date().isoformat():
        return existing  # 今天已进化过，跳过（幂等，省钱）

    a = analyze()
    source, hint = "dry-run", ""
    if dry_run:
        hint = _fallback_hint(a)
    else:
        hint = _llm_hint(a) or _fallback_hint(a)
        source = "llm" if hint and hint != _fallback_hint(a) else "fallback"

    state = {
        "ts": now.isoformat(timespec="seconds"),
        "date": now.date().isoformat(),
        "ranking": a["ranking"],
        "best_ctype": a["best"]["ctype"] if a["best"] else None,
        "hot_words": a["hot"],
        "cold_words": a["cold"],
        "prompt_hint": hint,
        "source": source,
    }
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return state


def ensure_today(dry_run=False):
    """供 daily_publish 在发帖前调用：今天未进化则进化一次，失败也不阻断。"""
    try:
        return evolve(dry_run=dry_run)
    except Exception as e:
        print(f"[self_evolve] 进化异常（忽略）：{e}", file=sys.stderr, flush=True)
        return _load_json(STATE, {})


def prompt_hint() -> str:
    """返回当前进化的调优 hint（供 translate 注入生成提示词）。"""
    return _load_json(STATE, {}).get("prompt_hint", "")


def review() -> str:
    s = _load_json(STATE, {})
    if not s:
        return "尚无进化状态，先跑一次 evolve。"
    lines = [f"进化状态（{s.get('date', '?')} / 来源 {s.get('source', '?')}）："]
    for r in s.get("ranking", []):
        lines.append(f"  {r['ctype']:<13} score={r['score']}  n={r['n']}")
    if s.get("best_ctype"):
        lines.append(f"最佳类型：{s['best_ctype']}")
    if s.get("hot_words"):
        lines.append(f"热词：{'、'.join(s['hot_words'])}")
    if s.get("cold_words"):
        lines.append(f"冷词：{'、'.join(s['cold_words'])}")
    if s.get("prompt_hint"):
        lines.append(f"今日调优 hint：{s['prompt_hint']}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="每日发帖前本地自进化")
    ap.add_argument("--dry-run", action="store_true", help="只本地分析 + 免费 fallback，不调 API")
    ap.add_argument("--force", action="store_true", help="强制今天再进化一次")
    ap.add_argument("--review", action="store_true", help="打印当前进化状态")
    args = ap.parse_args()

    if args.review:
        print(review())
        return
    a = analyze()
    print("本地统计（免费）：")
    if a["ranking"]:
        for r in a["ranking"]:
            print(f"  {r['ctype']:<13} score={r['score']}  n={r['n']}")
    else:
        print("  （暂无效果反馈数据）")
    if a["hot"]:
        print(f"  热词：{'、'.join(a['hot'])}")
    if a["cold"]:
        print(f"  冷词：{'、'.join(a['cold'])}")

    st = evolve(dry_run=args.dry_run, force=args.force)
    print(f"\n进化完成（{st.get('source')}）：")
    print(f"  今日 hint：{st.get('prompt_hint')}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"[致命错误] {e}", file=sys.stderr, flush=True)
        sys.exit(1)
