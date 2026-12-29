#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal resident local OpenAI-compatible server for Agent planning.

One model is loaded once at process start; requests reuse the same weights.
This is a local, loopback-only inference service (no network egress, no training).
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

MODEL = os.environ.get("YJ_MODEL", "/data/audio/yehaochuan/TTS-TraceBench/pretrained/Qwen3.5-4B")
PORT = int(os.environ.get("YJ_PORT", "18080"))
MODE = os.environ.get("YJ_QUANT", "4bit")
MODEL_ID = os.environ.get("YJ_MODEL_ID", os.path.basename(MODEL.rstrip("/")))
MAX_NEW_DEFAULT = int(os.environ.get("YJ_MAX_NEW_TOKENS", "700"))
LOG = os.environ.get("YJ_SERVER_LOG", "")

_lock = threading.Lock()
_tok = None
_model = None
_load_seconds = None
_peak_gb = None


def log(rec):
    if not LOG:
        return
    try:
        with open(LOG, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def load():
    global _tok, _model, _load_seconds, _peak_gb
    t0 = time.monotonic()
    _tok = AutoTokenizer.from_pretrained(MODEL, local_files_only=True, trust_remote_code=True)
    kwargs = {"local_files_only": True, "trust_remote_code": True}
    if MODE == "4bit":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
        kwargs["device_map"] = {"": 0}
        _model = AutoModelForCausalLM.from_pretrained(MODEL, **kwargs)
    else:
        _model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16, **kwargs).to("cuda:0")
    _model.eval()
    _load_seconds = round(time.monotonic() - t0, 3)
    _peak_gb = round(torch.cuda.max_memory_allocated() / 1e9, 3)
    log({"event": "loaded", "model": MODEL, "model_id": MODEL_ID, "mode": MODE,
         "load_seconds": _load_seconds, "peak_gpu_gb": _peak_gb})


def _extract_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        return text[start:end + 1]
    return text


def generate(messages, max_tokens=None):
    if _tok is None or _model is None:
        raise RuntimeError("model not loaded")
    try:
        text = _tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                        enable_thinking=False)
    except TypeError:
        text = _tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = _tok([text], return_tensors="pt").to("cuda:0")
    max_new = int(max_tokens or MAX_NEW_DEFAULT)
    with _lock, torch.inference_mode():
        out = _model.generate(**inputs, max_new_tokens=max_new, do_sample=False,
                              pad_token_id=_tok.eos_token_id)
        raw = _tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        peak = round(torch.cuda.max_memory_allocated() / 1e9, 3)
    return _extract_json(raw), {"prompt_tokens": int(inputs["input_ids"].shape[1]),
                                "completion_tokens": int(out.shape[1] - inputs["input_ids"].shape[1]),
                                "peak_gpu_gb": peak}


class Handler(BaseHTTPRequestHandler):
    server_version = "YJLocalLLM/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/health", "/v1/models"):
            payload = {"object": "list", "data": [{"id": MODEL_ID, "object": "model"}]}
            if self.path == "/health":
                payload = {"status": "ok", "model": MODEL, "model_id": MODEL_ID, "mode": MODE,
                           "loaded": _model is not None, "load_seconds": _load_seconds,
                           "peak_gpu_gb": _peak_gb, "pid": os.getpid()}
            self._send(200, payload)
            return
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path.rstrip("/") not in ("/v1/chat/completions", "/chat/completions"):
            self._send(404, {"error": "not found"})
            return
        try:
            n = int(self.headers.get("Content-Length") or "0")
            data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            messages = data.get("messages") or []
            if not isinstance(messages, list) or not messages:
                raise ValueError("messages must be a non-empty list")
            t0 = time.monotonic()
            content, usage = generate(messages, data.get("max_tokens"))
            elapsed = round(time.monotonic() - t0, 3)
            log({"event": "request", "model_id": MODEL_ID, "elapsed_s": elapsed,
                 "peak_gpu_gb": usage.get("peak_gpu_gb"), "prompt_tokens": usage.get("prompt_tokens"),
                 "completion_tokens": usage.get("completion_tokens"), "output_chars": len(content)})
            self._send(200, {
                "id": "chatcmpl-local-%d" % int(time.time() * 1000),
                "object": "chat.completion",
                "created": int(time.time()),
                "model": MODEL_ID,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": usage.get("prompt_tokens", 0),
                          "completion_tokens": usage.get("completion_tokens", 0),
                          "total_tokens": usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)},
                "local_elapsed_s": elapsed,
                "peak_gpu_gb": usage.get("peak_gpu_gb"),
            })
        except Exception as exc:
            self._send(500, {"error": "%s: %s" % (type(exc).__name__, exc)})


def main():
    load()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(json.dumps({"status": "listening", "port": PORT, "model": MODEL, "model_id": MODEL_ID,
                      "mode": MODE, "load_seconds": _load_seconds, "peak_gpu_gb": _peak_gb}), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
