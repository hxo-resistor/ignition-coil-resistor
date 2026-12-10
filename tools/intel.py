#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""intel.py — 市场情报（花钱买情报）：抓取国内电子元器件缺货/采购痛点等真实行情。

每天允许调用少量便宜的搜索接口（Tavily，HXO_TAVILY_API_KEY），结果缓存到
work/market_intel.json（按日去重，一天最多跑 MAX_QUERIES 次，绝不重复烧钱）。

无 key / 调用失败时返回缓存或空，绝不阻断流水线（闭门造车兜底）。

查询方向（国内采购侧）：
    - 电子元器件缺货型号 / 涨价 / 停产行情
    - 功率电阻 / 点火电阻 采购痛点
    - 电阻选型常见坑
"""
import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

REPO = Path(__file__).resolve().parent.parent
WORK = REPO / "work"
CACHE = WORK / "market_intel.json"

MAX_QUERIES = 3
QUERIES = [
    "电子元器件缺货型号 电阻 涨价 2026",
    "功率电阻 点火线圈抑制电阻 采购 痛点 缺货",
    "电阻选型 踩坑 供应商 交期",
]


def _tavily(query):
    """单次 Tavily 搜索，返回标题列表；无 key / 失败返回 []。"""
    key = os.environ.get("HXO_TAVILY_API_KEY", "").strip()
    if not key:
        return []
    try:
        import requests
        r = requests.post("https://api.tavily.com/search",
                          json={"api_key": key, "query": query, "max_results": 4},
                          timeout=30)
        r.raise_for_status()
        return [x.get("title", "") for x in r.json().get("results", []) if x.get("title")]
    except Exception as e:
        print(f"[intel] Tavily 搜索失败（忽略）：{e}", file=sys.stderr, flush=True)
        return []


def _load():
    if CACHE.exists():
        try:
            return json.loads(CACHE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save(d):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch(force=False):
    """拉取今日市场情报（带缓存）。返回 dict{date, shortage, pains, raw}。"""
    today = dt.date.today().isoformat()
    cached = _load()
    if not force and cached.get("date") == today:
        return cached
    if not os.environ.get("HXO_TAVILY_API_KEY", "").strip():
        return cached if cached else {"date": today, "shortage": [], "pains": [], "raw": []}

    shortage, pains, raw = [], [], []
    for q in QUERIES[:MAX_QUERIES]:
        for t in _tavily(q):
            raw.append(t)
            if any(k in t for k in ("缺货", "涨价", "停产", "断货", "交期", "缺料")):
                shortage.append(t)
            if any(k in t for k in ("痛点", "坑", "难", "采购", "选型", "踩坑")):
                pains.append(t)

    d = {
        "date": today,
        "shortage": list(dict.fromkeys(shortage))[:8],
        "pains": list(dict.fromkeys(pains))[:8],
        "raw": list(dict.fromkeys(raw)),
    }
    _save(d)
    return d


def summary_cn():
    """返回可注入中文内容的市场情报段落（无则空串）。"""
    d = fetch()
    parts = []
    if d.get("shortage"):
        parts.append("**缺货/行情**：" + "；".join(d["shortage"]))
    if d.get("pains"):
        parts.append("**采购痛点**：" + "；".join(d["pains"]))
    return "\n".join(parts) + "\n" if parts else ""


def main():
    ap = argparse.ArgumentParser(description="市场情报：抓取国内电子元器件缺货/采购痛点")
    ap.add_argument("--refresh", action="store_true", help="强制重新抓取（忽略当日缓存）")
    args = ap.parse_args()

    d = fetch(force=args.refresh)
    print(f"日期：{d.get('date')}  缺货 {len(d.get('shortage', []))} 条  痛点 {len(d.get('pains', []))} 条")
    s = summary_cn()
    print(s or "（暂无市场情报：未配置 HXO_TAVILY_API_KEY 或搜索无结果）")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"[致命错误] {e}", file=sys.stderr, flush=True)
        sys.exit(1)
