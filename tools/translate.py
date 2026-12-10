#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""translate.py — DeepSeek 自动翻译（中 → 英，B2B 电子专业语境）

默认使用 DeepSeek（国内直连、便宜、质量高）：
    DEEPSEEK_API_KEY   必填。API Key（申请：https://platform.deepseek.com）
    DEEPSEEK_BASE_URL  可选。默认 https://api.deepseek.com/v1

模型强制锁定为 deepseek-chat：绝对禁止调用 deepseek-reasoner（V4 Pro），
不接受任何环境变量或参数覆盖（用户指令）。

也可用通用 OpenAI 兼容变量覆盖 base url / key（接其它厂商时用）：
    HXO_LLM_API_KEY / HXO_LLM_BASE_URL

用法：
    python tools/translate.py --text "点火线圈抑制电阻怎么选？" --lang en
"""
import argparse
import os
import sys

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
# 用户指令：绝对禁止调用 deepseek-reasoner（V4 Pro），强制一律用 deepseek-chat。
# 仅保留一个模型常量，任何"核心/普通"路径都用它，不接受 env 或参数覆盖。
MODEL = "deepseek-chat"

# 强调：硬核 B2B 技术营销，工程师对工程师，专业严谨、数据说话、展示制造与品控实力
SYSTEM_PROMPT = (
    "You are a senior applications engineer writing technical B2B marketing content for a "
    "power-resistor manufacturer. Audience: design engineers, buyers, and OEM/ODM decision-makers. "
    "Tone: professional, rigorous, data-driven, engineer-to-engineer. No hype, no clickbait, no emoji. "
    "Translate the Chinese text into precise technical English. "
    "Keep numbers, units, formulas, tolerances, and product codes "
    "(IG-C, IG-F, IG-S, RXF, HVW, AEC-Q200, CISPR, RoHS, REACH, CQC, UL, kV, kΩ, ppm/°C, etc.) unchanged. "
    "Keep any '#' hashtags unchanged. "
    "When relevant, naturally emphasize manufacturing capability, 100% inspection, traceability, and certification. "
    "Output only the translated text — no explanations, no quotation marks, no extra commentary."
)


def is_configured() -> bool:
    return bool(_api_key())


def _api_key() -> str:
    return os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("HXO_LLM_API_KEY") or ""


def _base_url() -> str:
    return os.environ.get("HXO_LLM_BASE_URL") or os.environ.get("DEEPSEEK_BASE_URL") or DEFAULT_BASE_URL


def chat(system: str, user: str, temperature: float = 0.3) -> str:
    """通用 DeepSeek 对话（模型硬锁定为 deepseek-chat，带 token_guard 硬闸 + cost_guard 护栏）。

    不携带任何历史记录：每次只发送「系统提示词 + 当前文本」。
    """
    key = _api_key()
    if not key:
        raise RuntimeError("未配置 DEEPSEEK_API_KEY")
    # 硬闸：发请求前估算成本，超限直接 sys.exit（绝不后台循环）
    try:
        import token_guard  # noqa: E402
        token_guard.guard(system + user)
    except SystemExit:
        raise
    except Exception as e:
        print(f"[token_guard] 拦截异常: {e}", file=sys.stderr, flush=True)
    url = _base_url().rstrip("/") + "/chat/completions"
    payload = {
        "model": MODEL,  # 硬强制 deepseek-chat，禁止 reasoner
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
    }
    r = requests.post(url, json=payload, timeout=120,
                      headers={"Authorization": f"Bearer {key}"})
    r.raise_for_status()
    data = r.json()
    try:
        import cost_guard  # noqa: E402
        usage = data.get("usage", {})
        cost_guard.record(usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
    except Exception:
        pass
    return data["choices"][0]["message"]["content"].strip()


def chat_pro(system: str, user: str, temperature: float = 0.3) -> str:
    """核心长文推理专用（与 chat 同模型，模型已硬锁定 deepseek-chat）。"""
    return chat(system, user, temperature)


BATCH_SEP = "<<<SEP>>>"


def translate_batch(texts: list, target: str = "en"):
    """一次请求批量翻译多段文本，返回同序列表；失败返回 None（由调用方回退）。

    用于把 12 次碎片化调用合并成 1 次，砍掉重复系统提示词计费（约省 80%）。
    """
    if not texts or not is_configured():
        return None
    joined = f"\n{BATCH_SEP}\n".join(texts)
    system = (
        "You are a senior technical translator for B2B electronics content. "
        f"Translate each of the following {len(texts)} segments into English, keeping the exact same order. "
        f"Separate the translations with exactly this delimiter on its own line: {BATCH_SEP}. "
        "Output only the translations — no numbering, no quotes, no extra text, no explanations."
    )
    try:
        out = chat(system, joined, temperature=0.3)
    except Exception:
        return None
    parts = [p.strip() for p in out.split(BATCH_SEP)]
    if len(parts) != len(texts):
        return None
    return parts


def _effective_system_prompt() -> str:
    """翻译提示词 + 自进化模块的调优 hint（若有），退回到 self_optimize 静态 hint。"""
    hint = ""
    try:
        import self_evolve  # noqa: E402
        hint = self_evolve.prompt_hint()
    except Exception:
        hint = ""
    if not hint:
        try:
            import self_optimize  # noqa: E402
            hint = self_optimize.prompt_profile()
        except Exception:
            hint = ""
    if hint:
        return SYSTEM_PROMPT + "\n\nAdditional style guidance: " + hint
    return SYSTEM_PROMPT


def translate(text: str, target: str = "en") -> str:
    """翻译一段中文为英文。未配置 key 时抛出明确错误。"""
    if not text or not text.strip():
        return text
    if not is_configured():
        raise RuntimeError(
            "未配置 DEEPSEEK_API_KEY。请到 https://platform.deepseek.com 申请，"
            "然后用 `setx DEEPSEEK_API_KEY \"sk-...\"` 设置。"
        )
    return chat(_effective_system_prompt(), text, temperature=0.3)


def main():
    ap = argparse.ArgumentParser(description="DeepSeek 自动翻译")
    ap.add_argument("--text", required=True)
    ap.add_argument("--lang", default="en")
    args = ap.parse_args()
    if not is_configured():
        print("未配置 DEEPSEEK_API_KEY，无法翻译。", file=sys.stderr)
        raise SystemExit(2)
    print(translate(args.text, args.lang))


if __name__ == "__main__":
    main()
