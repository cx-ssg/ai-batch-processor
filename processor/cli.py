# ai-batch-processor CLI 入口
# 用法：
#   python -m processor.cli ./input --action polish -o ./output
#   python -m processor.cli ./input --action translate --api-url https://api.siliconflow.cn/v1
# key 优先级：--api-key > SILICONFLOW_API_KEY > DASHSCOPE_API_KEY > OPENAI_API_KEY（环境变量）
import argparse
import os
import sys

# 中文 Windows 管道/终端编码修复（L-117 教训）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from processor.processor import ACTIONS, process_dir

DEFAULT_API_URL = "https://api.siliconflow.cn/v1"


def resolve_key(explicit: str | None) -> str:
    if explicit:
        return explicit
    for env in ("SILICONFLOW_API_KEY", "DASHSCOPE_API_KEY", "OPENAI_API_KEY"):
        v = os.environ.get(env)
        if v:
            return v
    raise SystemExit(
        "错误：未找到 API key。用 --api-key 传入，或设置环境变量 "
        "SILICONFLOW_API_KEY / DASHSCOPE_API_KEY / OPENAI_API_KEY"
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="ai-batch-processor",
        description="批量调用 AI API 处理文本文件（润色/翻译/总结/纠错）",
    )
    ap.add_argument("input_dir", help="输入目录（.txt/.md 文件）")
    ap.add_argument("--action", choices=sorted(ACTIONS.keys()), required=True,
                    help="处理动作：polish=润色 / translate=翻译 / summarize=总结 / fix=纠错")
    ap.add_argument("-o", "--output", default="output", help="输出目录（默认 output/）")
    ap.add_argument("--api-url", default=DEFAULT_API_URL, help=f"OpenAI 兼容 API 地址（默认 {DEFAULT_API_URL}）")
    ap.add_argument("--api-key", help="API key（不传则读环境变量）")
    ap.add_argument("--model", default="deepseek-ai/DeepSeek-V3", help="模型名（默认 deepseek-ai/DeepSeek-V3）")
    args = ap.parse_args(argv)

    key = resolve_key(args.api_key)
    try:
        results = process_dir(
            args.input_dir, args.action, args.output,
            api_url=args.api_url, api_key=key, model=args.model,
        )
        print(f"✅ 处理完成 {len(results)} 个文件 → {args.output}")
        for r in results:
            print(f"  - {r}")
        return 0
    except Exception as e:
        print(f"错误：{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
