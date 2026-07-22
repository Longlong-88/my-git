"""CI i18n 翻译完整性检测 — 检测未翻译的 key 和多余的 key。

用法:
    python scripts/check_i18n.py                    # 检测所有语言
    python scripts/check_i18n.py --lang ja          # 仅检测日语
    python scripts/check_i18n.py --ci               # CI 模式 (非零退出码)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LOCALES_DIR = Path("frontend/src/i18n/locales")
SUPPORTED_LANGS = ["en", "zh", "ja"]


def load_locale(lang: str) -> dict[str, Any]:
    """加载语言文件。"""
    path = LOCALES_DIR / f"{lang}.json"
    if not path.exists():
        raise FileNotFoundError(f"语言文件不存在: {path}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def flatten_keys(obj: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """将嵌套 JSON 扁平化为 key → value 字典。"""
    result: dict[str, str] = {}
    for k, v in obj.items():
        full_key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            result.update(flatten_keys(v, full_key))
        else:
            result[full_key] = str(v)
    return result


def check_lang(
    base_lang: str = "en",
    target_lang: str = "ja",
) -> dict[str, Any]:
    """检查目标语言与基准语言的 key 差异。

    Returns:
        {
            "target": "ja",
            "missing_keys": [...],      # 基准有但目标没有的 key
            "extra_keys": [...],        # 目标有但基准没有的 key
            "untranslated_keys": [...], # 值与基准相同的 key (可能是未翻译)
            "coverage": 0.85,
            "total_base_keys": 655,
        }
    """
    base = load_locale(base_lang)
    target = load_locale(target_lang)

    base_flat = flatten_keys(base)
    target_flat = flatten_keys(target)

    base_keys = set(base_flat.keys())
    target_keys = set(target_flat.keys())

    missing = sorted(base_keys - target_keys)
    extra = sorted(target_keys - base_keys)

    # 值与基准完全相同的 key (可能是未翻译)
    untranslated = sorted(
        k for k in base_keys & target_keys
        if base_flat[k] == target_flat[k] and target_lang != base_lang
    )

    total_base = len(base_keys)
    translated = total_base - len(missing) - len(untranslated)
    coverage = translated / total_base if total_base > 0 else 0.0

    return {
        "target": target_lang,
        "base": base_lang,
        "missing_keys": missing,
        "extra_keys": extra,
        "untranslated_keys": untranslated,
        "coverage": round(coverage * 100, 1),
        "total_base_keys": total_base,
        "total_translated": translated,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="i18n 翻译完整性检测")
    parser.add_argument("--lang", type=str, help="仅检测指定语言")
    parser.add_argument("--ci", action="store_true", help="CI 模式: 问题导致非零退出码")
    parser.add_argument("--min-coverage", type=float, default=25.0, help="最低覆盖率阈值 (默认 25%%)")
    args = parser.parse_args()

    langs_to_check = [args.lang] if args.lang else [l for l in SUPPORTED_LANGS if l != "en"]

    all_ok = True

    for lang in langs_to_check:
        result = check_lang("en", lang)
        print(f"\n{'='*60}")
        print(f"  {lang} coverage: {result['coverage']}% ({result['total_translated']}/{result['total_base_keys']})")

        if result["missing_keys"]:
            print(f"\n  [WARN] Missing keys ({len(result['missing_keys'])}):")
            for k in result["missing_keys"][:20]:
                print(f"    - {k}")
            if len(result["missing_keys"]) > 20:
                print(f"    ... and {len(result['missing_keys']) - 20} more")

        if result["untranslated_keys"]:
            print(f"\n  [INFO] Untranslated keys (same as English, {len(result['untranslated_keys'])}):")
            for k in result["untranslated_keys"][:15]:
                print(f"    - {k}")
            if len(result["untranslated_keys"]) > 15:
                print(f"    ... and {len(result['untranslated_keys']) - 15} more")

        if result["extra_keys"]:
            print(f"\n  [INFO] Extra keys ({len(result['extra_keys'])}):")
            for k in result["extra_keys"][:10]:
                print(f"    - {k}")

        if result["coverage"] < args.min_coverage:
            print(f"\n  [FAIL] Coverage {result['coverage']}% below threshold {args.min_coverage}%")
            all_ok = False
        elif result["missing_keys"]:
            print(f"\n  [WARN] {len(result['missing_keys'])} missing keys (coverage {result['coverage']}%)")
        else:
            print(f"\n  [OK] Complete (coverage {result['coverage']}%)")

    if args.ci and not all_ok:
        sys.exit(1)

    print(f"\n{'='*60}")
    print("i18n check complete")


if __name__ == "__main__":
    main()
