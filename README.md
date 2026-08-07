# AI Batch Processor / AI 批量文本处理工具

Batch-process text files with AI (polish / translate / summarize / fix) in one command.
一条命令批量调用 AI 处理文本文件（润色 / 翻译 / 总结 / 纠错）。

![CI](https://img.shields.io/github/actions/workflow/status/cx-ssg/ai-batch-processor/test.yml)
**Python CLI · OpenAI-compatible API (BYOK) · 12 automated tests · Real API verified**
**Python CLI · OpenAI 兼容 API（BYOK）· 10 个自动化测试 · 真实 API 验证**

---

## 🚀 Quick start / 快速开始

```bash
pip install -r requirements.txt

# 处理目录下所有 .txt/.md 文件（输出到 output/）
python -m processor.cli ./input --action polish -o ./output

# 指定 API（默认 SiliconFlow，DeepSeek-V3 模型）
python -m processor.cli ./input --action translate \
  --api-url https://api.siliconflow.cn/v1 --api-key sk-xxx

# key 也可用环境变量：SILICONFLOW_API_KEY / DASHSCOPE_API_KEY / OPENAI_API_KEY
```


## 🎬 演示 / Demo

![demo](demos/demo.gif)

## ✨ Features / 功能

- **4 种动作**：`polish`（润色，保持原文语言）/ `translate`（翻译成中文）/ `summarize`（总结要点）/ `fix`（纠错）
- **批量处理**：目录下所有 `.txt` / `.md` 文件，原文件不动，输出到独立目录
- **BYOK**：任何 OpenAI 兼容 API（SiliconFlow / DeepSeek / OpenAI / 本地 Ollama…），key 走环境变量不落盘
- **健壮性**：API 失败自动重试（2 次退避）、HTTP 错误明确报错、输出命名 `文件_动作.后缀`
- **Tested**：12 pytest 用例（本地 mock API，不依赖外网/真实 key）
- **Real API verified**：SiliconFlow DeepSeek-V3 实测润色 ✅（`examples/output/`）

## 📦 Structure / 结构

```
processor/
├── processor.py   # 核心：ACTIONS 模板 / read_text_files / call_api(重试) / process_file / process_dir
└── cli.py         # CLI 入口（argparse，key 优先级 --api-key > 环境变量）
tests/
└── test_processor.py  # 10 用例：mock OpenAI 兼容 API + 重试/失败路径
examples/
└── input/ + output/   # 真实 API 处理示例（README_CN_polished.txt）
```

## 🧪 Test / 测试

```bash
python -m pytest tests/ -q   # 10 passed（mock API，离线可跑）
```

## 🛠 Use cases / 适用场景

- 批量润色：文章/产品描述/邮件模板批量加工
- 批量翻译：文档库中英转换
- 批量总结：会议纪要/报告/网页文本提炼要点
- 批量纠错：用户反馈/评论数据清洗

## ⚖️ License

MIT © 2026 cx-ssg
