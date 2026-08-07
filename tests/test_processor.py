# ai-batch-processor 测试（本地 mock OpenAI 兼容 API，不依赖真实 key/外网）
import threading
import http.server
import socketserver
import json
import subprocess
import pytest
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from processor.processor import (
    ACTIONS, DEFAULT_MODEL, build_messages, read_text_files, call_api, process_file, process_dir,
)

# ---- mock OpenAI 兼容 API ----
STATE = {"fail_first": False, "fail_all": False, "fail_401": False, "calls": []}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        STATE["calls"].append(body)
        if STATE["fail_401"]:
            self.send_response(401)
            self.end_headers()
            self.wfile.write(b'{"error": "unauthorized"}')
            return
        if STATE["fail_all"]:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b'{"error": "internal"}')
            return
        if STATE["fail_first"] and len(STATE["calls"]) == 1:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b'{"error": "internal"}')
            return
        # 回显 user 内容（方便断言 prompt 结构）
        user_text = body["messages"][-1]["content"]
        resp = {
            "choices": [{"message": {"content": f"[MOCK:{user_text[:12]}]"}}],
            "usage": {"total_tokens": 10},
        }
        data = json.dumps(resp).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def api():
    with socketserver.TCPServer(("127.0.0.1", 0), Handler) as httpd:
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        yield f"http://127.0.0.1:{httpd.server_address[1]}/v1"
        httpd.shutdown()


@pytest.fixture(autouse=True)
def reset_state():
    STATE["fail_first"] = False
    STATE["fail_all"] = False
    STATE["fail_401"] = False
    STATE["calls"] = []
    yield


@pytest.fixture
def input_dir(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    (d / "a.txt").write_text("这是一段需要处理的文本。", encoding="utf-8")
    (d / "b.md").write_text("Second document to process.", encoding="utf-8")
    (d / "skip.log").write_text("should be ignored", encoding="utf-8")
    return d


def test_actions_defined():
    assert set(ACTIONS.keys()) == {"polish", "translate", "summarize", "fix"}
    # 逐动作精确断言（L-135 审计 B5：不用 OR 组合弱断言）
    assert "润色" in ACTIONS["polish"] and "保持原文语言" in ACTIONS["polish"]
    assert "翻译成中文" in ACTIONS["translate"]
    assert "总结" in ACTIONS["summarize"] and "3-5 句" in ACTIONS["summarize"]
    assert "修正" in ACTIONS["fix"] and "错别字" in ACTIONS["fix"]


def test_build_messages_polish():
    msgs = build_messages("polish", "hello world")
    assert msgs[0]["role"] == "system"
    assert "润色" in msgs[0]["content"]
    assert msgs[1] == {"role": "user", "content": "hello world"}


def test_read_text_files(input_dir):
    files = read_text_files(str(input_dir))
    names = sorted(os.path.basename(f) for f in files)
    assert names == ["a.txt", "b.md"]  # skip.log 被排除


def test_read_text_files_empty(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError):
        read_text_files(str(empty))


def test_call_api(api):
    out = call_api("polish", "测试内容", api_url=api, api_key="sk-test")
    assert out == "[MOCK:测试内容]"
    req = STATE["calls"][0]
    assert req["model"] == DEFAULT_MODEL  # L-135 审计 B4：精确断言非空断言
    assert req["messages"][0]["role"] == "system"


def test_call_api_retry(api):
    """首次 500 → 重试成功"""
    STATE["fail_first"] = True
    out = call_api("polish", "测试内容", api_url=api, api_key="sk-test")
    assert out == "[MOCK:测试内容]"
    assert len(STATE["calls"]) == 2


def test_call_api_final_failure(api):
    """连续失败 → 抛出异常"""
    STATE["fail_all"] = True
    with pytest.raises(Exception):
        call_api("polish", "x", api_url=api, api_key="k", max_retries=1)


def test_call_api_4xx_no_retry(api):
    """4xx（key 错误等）立即失败，不重试（L-135 审计 B3）"""
    STATE["fail_401"] = True
    with pytest.raises(RuntimeError):
        call_api("polish", "x", api_url=api, api_key="bad-key")
    assert len(STATE["calls"]) == 1  # 只调一次


def test_process_file_non_utf8(tmp_path):
    """非 UTF-8 文件报错必须含文件路径（L-135 审计 A1）"""
    src = tmp_path / "gbk.txt"
    src.write_bytes("中文内容".encode("gbk"))
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(ValueError) as exc:
        process_file(str(src), "polish", out_dir=str(out), api_url="http://x", api_key="k")
    assert str(src) in str(exc.value)


def test_process_file(api, tmp_path):
    src = tmp_path / "in.txt"
    src.write_text("原文内容", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    result = process_file(str(src), "polish", out_dir=str(out), api_url=api, api_key="sk-test")
    assert result.endswith("_polished.txt")
    content = open(result, encoding="utf-8").read()
    assert content.startswith("[MOCK:原文内容]")


def test_process_dir(api, input_dir, tmp_path):
    out = tmp_path / "out"
    results = process_dir(str(input_dir), "translate", out_dir=str(out), api_url=api, api_key="k")
    assert len(results) == 2
    assert sorted(os.path.basename(r) for r in results) == ["a_translated.txt", "b_translated.md"]
    # 原文件未被改动
    assert (input_dir / "a.txt").read_text(encoding="utf-8") == "这是一段需要处理的文本。"


def test_cli_integration(api, input_dir, tmp_path):
    out = tmp_path / "out"
    r = subprocess.run(
        [sys.executable, "-m", "processor.cli", str(input_dir),
         "--action", "summarize", "-o", str(out),
         "--api-url", api, "--api-key", "sk-test"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert r.returncode == 0, r.stderr
    assert sorted(os.listdir(out)) == ["a_summarized.txt", "b_summarized.md"]
