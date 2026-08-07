# ai-batch-processor 核心模块：批量调用 OpenAI 兼容 API 处理文本文件
import os
import time

# 支持的文件扩展名
SUPPORTED_EXTS = {".txt", ".md"}

# 动作 → system prompt（对齐 AI 文本助手模板思路）
ACTIONS = {
    "polish": "请润色以下文本，使其更流畅、专业、有感染力。保持原文语言。只输出润色后的文本，不要任何解释。",
    "translate": "请将以下文本翻译成中文。只输出翻译结果，不要任何解释。",
    "summarize": "请用 3-5 句话总结以下文本的核心要点。只输出总结，不要任何解释。",
    "fix": "请修正以下文本中的错别字、语法错误和不通顺之处，保持原意。只输出修正后的文本，不要任何解释。",
}

DEFAULT_MODEL = "deepseek-ai/DeepSeek-V3"
DEFAULT_TIMEOUT = 60
RETRY_DELAY = 2.0

# 动作 → 输出文件后缀（统一过去式命名：polished/translated/summarized/fixed）
OUTPUT_SUFFIX = {
    "polish": "polished",
    "translate": "translated",
    "summarize": "summarized",
    "fix": "fixed",
}


def build_messages(action: str, text: str) -> list[dict]:
    """构造 OpenAI 兼容 messages"""
    return [
        {"role": "system", "content": ACTIONS[action]},
        {"role": "user", "content": text},
    ]


def read_text_files(input_dir: str) -> list[str]:
    """读取目录下所有支持的文本文件（排序稳定）。无文件抛 ValueError。"""
    files = []
    for name in sorted(os.listdir(input_dir)):
        if os.path.splitext(name)[1].lower() in SUPPORTED_EXTS:
            files.append(os.path.join(input_dir, name))
    if not files:
        raise ValueError(f"目录 {input_dir} 没有找到 {sorted(SUPPORTED_EXTS)} 文本文件")
    return files


def call_api(action: str, text: str, api_url: str, api_key: str,
             model: str = DEFAULT_MODEL, max_retries: int = 2,
             timeout: int = DEFAULT_TIMEOUT) -> str:
    """调用 OpenAI 兼容 /chat/completions。
    网络错误/5xx 重试 max_retries 次；4xx（key 错/限流等）立即失败不重试（L-135 审计 B3）。"""
    import requests

    payload = {
        "model": model,
        "messages": build_messages(action, text),
        "temperature": 0.3,
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    url = api_url.rstrip("/") + "/chat/completions"

    last_err = None
    for attempt in range(max_retries + 1):
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
            if 400 <= resp.status_code < 500:
                # 4xx 是请求/凭证问题，重试无意义
                raise RuntimeError(f"API 请求被拒绝（HTTP {resp.status_code}）：{resp.text[:200]}")
            last_err = f"HTTP {resp.status_code}: {resp.text[:200]}"
        except RuntimeError:
            raise
        except Exception as e:
            last_err = str(e)
        if attempt < max_retries:
            time.sleep(RETRY_DELAY * (attempt + 1))
    raise RuntimeError(f"API 调用失败（已重试 {max_retries} 次）：{last_err}")


def process_file(src_path: str, action: str, out_dir: str, api_url: str, api_key: str,
                 model: str = DEFAULT_MODEL) -> str:
    """处理单个文件 → 输出文件路径。原文件不改动。"""
    try:
        with open(src_path, encoding="utf-8") as f:
            text = f.read()
    except UnicodeDecodeError:
        # L-135 审计 A1：非 UTF-8 文件报错必须含文件路径，便于定位坏文件
        raise ValueError(f"文件 {src_path} 不是 UTF-8 编码，已跳过（可用文本工具转码后重试）")
    result = call_api(action, text, api_url=api_url, api_key=api_key, model=model)

    base, ext = os.path.splitext(os.path.basename(src_path))
    out_name = f"{base}_{OUTPUT_SUFFIX[action]}{ext}"
    out_path = os.path.join(out_dir, out_name)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(result + "\n")
    return out_path


def process_dir(input_dir: str, action: str, out_dir: str, api_url: str, api_key: str,
                model: str = DEFAULT_MODEL) -> list[str]:
    """批量处理目录下所有文本文件。任一失败抛异常（不静默跳过）。"""
    os.makedirs(out_dir, exist_ok=True)
    files = read_text_files(input_dir)
    results = []
    for f in files:
        results.append(process_file(f, action, out_dir, api_url=api_url, api_key=api_key, model=model))
    return results
