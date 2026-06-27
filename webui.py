#!/usr/bin/env python3
"""
ChatCTF Web GUI — Gradio-based web interface for the multi-agent CTF solver.

Usage:
    python webui.py [--port PORT] [--share]

Requires:
    model_conf.py  (copy from model_conf_blank.py and fill in your API keys)
"""

from __future__ import annotations

import asyncio
import queue
import threading
import time
import traceback
import sys
import os
import warnings

warnings.filterwarnings("ignore", category=UserWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Model configuration check ────────────────────────────────────────────────
_MODEL_OK = False
_MODEL_ERR = ""
try:
    from model_conf import get_model, get_mini_model  # noqa: F401

    _MODEL_OK = True
except ImportError as exc:
    _MODEL_ERR = (
        f"model_conf.py not found ({exc}).\n"
        "Copy model_conf_blank.py → model_conf.py and add your API keys."
    )
except Exception as exc:
    _MODEL_ERR = f"model_conf.py failed to load: {exc}"

# ── Imports from the project ─────────────────────────────────────────────────
from colorama import init as _colorama_init

_colorama_init()

import gradio as gr  # noqa: E402
import ctf_agents  # noqa: E402
from ctf_agents import messagePrint as _original_message_print  # noqa: E402
from langchain_core.messages import BaseMessage  # noqa: E402

# =============================================================================
# Message streaming bridge (agent thread ↔ Gradio main thread)
# =============================================================================

_msg_queue: queue.Queue = queue.Queue()
_cancel: threading.Event = threading.Event()
_agent_thread: threading.Thread | None = None


def _web_message_print(message: BaseMessage, node: str) -> None:
    """Drop-in replacement for ctf_agents.messagePrint that pushes into a
    thread-safe queue so the Gradio generator can stream the content."""
    msg_type = getattr(message, "type", "unknown")

    # ── Normalise content to a plain string ──────────────────────────────
    content = ""
    raw = getattr(message, "content", "")
    if isinstance(raw, str):
        content = raw
    elif isinstance(raw, list):
        parts: list[str] = []
        for item in raw:
            if isinstance(item, dict):
                parts.append(item.get("text", str(item)))
            else:
                parts.append(str(item))
        content = "\n".join(parts)

    # ── Extract tool-call metadata ───────────────────────────────────────
    tool_calls: list[dict] = []
    for tc in getattr(message, "tool_calls", []) or []:
        tool_calls.append(
            {"name": tc.get("name", "?"), "args": dict(tc.get("args", {}))}
        )

    _msg_queue.put(
        {
            "type": msg_type,
            "node": node,
            "content": content.strip(),
            "tool_calls": tool_calls,
        }
    )

    # Forward to the original function so console output is preserved.
    _original_message_print(message, node)


def _agent_runner(prompt: str, enable_rag: bool, enable_burp: bool, burp_url: str):
    """Run the LangGraph agent inside a dedicated event loop on a daemon thread."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        ctf_agents.enable_rag_tool = enable_rag
        ctf_agents.enable_burp_mcp = enable_burp
        if enable_burp:
            ctf_agents.burp_mcp_url = burp_url
        ctf_agents.refresh_tool_list(enable_burp)

        loop.run_until_complete(ctf_agents.run_graph(prompt))
    except Exception:
        _msg_queue.put(
            {
                "type": "__error__",
                "node": "system",
                "content": traceback.format_exc(),
                "tool_calls": [],
            }
        )
    finally:
        loop.close()
        _msg_queue.put(
            {"type": "__done__", "node": "", "content": "", "tool_calls": []}
        )


def run_agent_stream(
    prompt: str,
    enable_rag: bool = False,
    enable_burp: bool = False,
    burp_url: str = "http://127.0.0.1:9876/sse",
):
    """Generator that launches the agent on a background thread and yields
    accumulated assistant-message lists as they arrive.

    Yields ``list[dict]`` — a sequence of ``{"role": "assistant", "content": …}``
    dicts that can be appended directly to a Gradio Chatbot history.
    """
    global _msg_queue, _cancel, _agent_thread

    _msg_queue = queue.Queue()
    _cancel.clear()

    # Monkey-patch the print hook so we capture everything.
    ctf_agents.messagePrint = _web_message_print

    # Launch agent in a background daemon thread.
    _agent_thread = threading.Thread(
        target=_agent_runner,
        args=(prompt, enable_rag, enable_burp, burp_url),
        daemon=True,
        name="chatctf-agent",
    )
    _agent_thread.start()

    chat_log: list[dict] = []

    while True:
        if _cancel.is_set():
            chat_log.append(
                {"role": "assistant", "content": "⏹ **Stopped by user.**"}
            )
            yield chat_log
            return

        try:
            msg = _msg_queue.get(timeout=0.15)
        except queue.Empty:
            continue

        kind = msg["type"]

        if kind == "__done__":
            break

        if kind == "__error__":
            chat_log.append(
                {
                    "role": "assistant",
                    "content": f"❌ **Agent error**\n```\n{msg['content'][:2000]}\n```",
                }
            )
            yield chat_log
            return

        formatted = _format_event(msg)
        if formatted:
            chat_log.append({"role": "assistant", "content": formatted})
            yield chat_log

    # Final yield to flush.
    yield chat_log

    # Restore original print function.
    ctf_agents.messagePrint = _original_message_print


# ── Event formatter ──────────────────────────────────────────────────────────


def _format_event(msg: dict) -> str | None:
    """Convert a raw agent-message dict into a Markdown string for the chatbot."""
    kind = msg["type"]
    node = msg["node"].capitalize()
    content = msg["content"]
    tool_calls: list[dict] = msg.get("tool_calls", [])

    if kind == "ai":
        parts: list[str] = []

        if content and content not in ("flag found", "[flag found]"):
            parts.append(f"### 🤖 {node}\n\n{content}")

        for tc in tool_calls:
            name = tc.get("name", "?")
            args = tc.get("args", {})
            args_str = "\n".join(
                f"- `{k}`: `{str(v)[:100]}`" for k, v in args.items()
            )
            parts.append(f"### 🔧 {node} → Tool: `{name}`\n\n{args_str}")

        return "\n\n".join(parts) if parts else None

    if kind == "tool":
        if content and content != "null":
            capped = content if len(content) <= 800 else content[:800] + "\n\n… *(truncated)*"
            return f"### 📋 Tool Output\n\n```\n{capped}\n```"

    return None


# =============================================================================
# Gradio application
# =============================================================================

_CUSTOM_CSS = """
#chatctf-header {
    text-align: center;
    padding: 28px 20px;
    background: linear-gradient(135deg, #0d1117 0%, #161b22 50%, #1c2333 100%);
    color: #c9d1d9;
    border-radius: 14px;
    margin-bottom: 18px;
    border: 1px solid #30363d;
}
#chatctf-header h1 {
    font-size: 2.3em;
    margin: 0 0 6px 0;
    background: linear-gradient(90deg, #58a6ff, #bc8cff);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    font-weight: 700;
}
#chatctf-header p {
    opacity: 0.75;
    margin: 0;
    font-size: 1.05em;
}
.sidebar-box {
    border: 1px solid var(--border-color-primary);
    border-radius: 10px;
    padding: 12px 16px;
    margin-bottom: 14px;
}
footer { visibility: hidden; }
"""


def _build_ui():
    with gr.Blocks(
        css=_CUSTOM_CSS,
        theme=gr.themes.Soft(
            primary_hue=gr.themes.colors.blue,
            secondary_hue=gr.themes.colors.purple,
        ),
        title="ChatCTF — Autonomous CTF Solver",
    ) as app:
        # ── Header ───────────────────────────────────────────────────────
        gr.HTML(
            """
        <div id="chatctf-header">
            <h1>🚩 ChatCTF</h1>
            <p>Multi-Agent Autonomous CTF Solver · Planner + Executor + Summarizer</p>
        </div>
        """
        )

        with gr.Row(equal_height=False):
            # ── Sidebar ──────────────────────────────────────────────────
            with gr.Column(scale=1, min_width=270):
                gr.Markdown("## ⚙️ Settings")

                with gr.Group():
                    gr.Markdown("### 🔌 Optional Tools")
                    enable_rag = gr.Checkbox(
                        label="RAG Knowledge Base",
                        value=False,
                        info="Query cybersecurity handbooks (CTF101, CTF-Web-CN) during solving.",
                    )
                    enable_burp = gr.Checkbox(
                        label="Burp Suite MCP",
                        value=False,
                        info="Pull proxy tools from a Burp Suite MCP server.",
                    )
                    burp_url = gr.Textbox(
                        label="MCP Endpoint",
                        value="http://127.0.0.1:9876/sse",
                        visible=False,
                        placeholder="http://host:port/sse",
                    )

                status = gr.Textbox(
                    label="Status",
                    value="Idle",
                    interactive=False,
                    max_lines=1,
                    container=True,
                )

                gr.Markdown(
                    """
                ---
                ### ℹ️ Architecture

                **ChatCTF** orchestrates three agent roles:

                1. **Planner** — analyses the challenge, devises strategy, assigns parallel tasks
                2. **Executors** — carry out tool calls (shell, sqlmap, curl, …)
                3. **Summarizer** — extracts the flag and produces a WriteUp

                **Built-in tools:**
                - Kali Linux sandbox (`run_cmd`)
                - File transfer into the sandbox
                - Burp Suite MCP integration
                - RAG retrieval from CTF handbooks

                > ⚠️ Requires `model_conf.py` with valid API credentials.
                """
                )

            # ── Main chat panel ──────────────────────────────────────────
            with gr.Column(scale=2):
                chatbot = gr.Chatbot(
                    label="Agent Dialogue",
                    height=540,
                    layout="panel",
                )

                with gr.Row():
                    prompt_box = gr.Textbox(
                        label="CTF Challenge",
                        placeholder=(
                            "Paste a URL, a path to challenge files, or describe the target…\n"
                            "e.g. \"http://10.10.10.5:8080/login — find the admin flag\""
                        ),
                        scale=5,
                        lines=2,
                        autofocus=True,
                    )

                with gr.Row():
                    run_btn = gr.Button("▶ Start Solving", variant="primary", size="lg")
                    stop_btn = gr.Button("⏹ Stop", variant="stop", size="lg")
                    clear_btn = gr.Button("🗑 Clear Chat", variant="secondary")

        # ── Event wiring ─────────────────────────────────────────────────

        def _toggle_burp(checked: bool):
            return gr.Textbox(visible=checked)

        enable_burp.change(_toggle_burp, [enable_burp], [burp_url])

        def _handle_submit(prompt, rag_on, burp_on, burp_url_val, history):
            if not _MODEL_OK:
                yield (history or []), f"❌ {_MODEL_ERR}"
                return

            if not prompt or not prompt.strip():
                yield (history or []), "Enter a problem description first."
                return

            history = list(history or [])
            history.append({"role": "user", "content": prompt})
            yield history, "🔍 Planning…"

            try:
                for assistant_msgs in run_agent_stream(
                    prompt,
                    enable_rag=rag_on,
                    enable_burp=burp_on,
                    burp_url=burp_url_val,
                ):
                    # Rebuild: user message(s) + latest assistant messages
                    rebuilt = [m for m in history if m["role"] == "user"]
                    rebuilt.extend(assistant_msgs)
                    yield rebuilt, "⚙️ Solving…"

            except Exception as exc:
                history.append(
                    {"role": "assistant", "content": f"❌ **Unexpected error:** {exc}"}
                )
                yield history, "Error"

            yield history, "✅ Finished"

        def _stop():
            global _cancel
            _cancel.set()
            return "⏹ Stopping…"

        def _clear():
            return [], "Idle"

        run_btn.click(
            _handle_submit,
            [prompt_box, enable_rag, enable_burp, burp_url, chatbot],
            [chatbot, status],
        )

        stop_btn.click(_stop, None, [status])

        clear_btn.click(_clear, None, [chatbot, status])

        prompt_box.submit(
            _handle_submit,
            [prompt_box, enable_rag, enable_burp, burp_url, chatbot],
            [chatbot, status],
        )

        # ── Quick-start examples ─────────────────────────────────────────
        gr.Examples(
            examples=[
                ["http://testphp.vulnweb.com/ — scan for vulnerabilities and report findings"],
                [
                    "The CTF challenge is at http://challenge.local:8000 with a login form. Find the admin flag."
                ],
                [
                    "Analyse the vulnerable binary at /path/to/challenge. Exploit the buffer overflow to get the flag."
                ],
            ],
            inputs=[prompt_box],
            label="💡 Quick Examples",
        )

    return app


# =============================================================================
# Entry point
# =============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="ChatCTF Web GUI — Gradio-based multi-agent CTF solver interface"
    )
    parser.add_argument(
        "--port", type=int, default=7860, help="Port to listen on (default: 7860)"
    )
    parser.add_argument(
        "--share",
        action="store_true",
        help="Create a public temporary Gradio sharing link",
    )
    parser.add_argument(
        "--host", type=str, default="0.0.0.0", help="Bind address (default: 0.0.0.0)"
    )
    args = parser.parse_args()

    demo = _build_ui()

    print(f"🚩 ChatCTF Web GUI → http://{args.host}:{args.port}")
    if not _MODEL_OK:
        print(f"⚠️  {_MODEL_ERR}")
    print("   Press Ctrl+C to stop.\n")

    demo.queue(default_concurrency_limit=1).launch(
        server_name=args.host,
        server_port=args.port,
        share=args.share,
        show_error=True,
    )
