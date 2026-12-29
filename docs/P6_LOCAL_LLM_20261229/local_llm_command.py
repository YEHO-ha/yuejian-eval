#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Command-transport bridge for a local Qwen planner.

stdin: one planning prompt
stdout: one JSON object only
This is the compatibility path for `agent.llm_backend.CommandBackend`; for
throughput use the resident `local_llm_server.py` OpenAI-compatible service.

Environment:
  YJ_MODEL       model directory (default Qwen3.5-4B local path)
  YJ_QUANT       4bit (default) or bf16
  YJ_MAX_NEW_TOKENS default 700
  YJ_QWEN_LOG    optional JSONL runtime log
No network, training, or writes outside the optional log.
"""
import json
import os
import re
import sys
import time

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

MODEL = os.environ.get("YJ_MODEL", "/data/audio/yehaochuan/TTS-TraceBench/pretrained/Qwen3.5-4B")
MODE = os.environ.get("YJ_QUANT", "4bit")
MAX_NEW = int(os.environ.get("YJ_MAX_NEW_TOKENS", "700"))
LOG = os.environ.get("YJ_QWEN_LOG", "")


def log(rec):
    if LOG:
        try:
            with open(LOG, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            pass


def extract_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start >= 0 and end > start else text


def main():
    prompt = sys.stdin.read()
    if not prompt.strip():
        print("{}")
        return 0
    t0 = time.monotonic()
    tok = AutoTokenizer.from_pretrained(MODEL, local_files_only=True, trust_remote_code=True)
    kwargs = {"local_files_only": True, "trust_remote_code": True}
    if MODE == "4bit":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
        kwargs["device_map"] = {"": 0}
        model = AutoModelForCausalLM.from_pretrained(MODEL, **kwargs)
    else:
        model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16, **kwargs).to("cuda:0")
    model.eval()
    messages = [
        {"role": "system", "content": "You are a strict structured task planner. Return exactly one JSON object."},
        {"role": "user", "content": prompt},
    ]
    try:
        text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok([text], return_tensors="pt").to("cuda:0")
    with torch.inference_mode():
        out = model.generate(**inputs, max_new_tokens=MAX_NEW, do_sample=False,
                             pad_token_id=tok.eos_token_id)
    raw = tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    print(extract_json(raw))
    log({"event": "complete", "elapsed_s": round(time.monotonic() - t0, 3),
         "peak_gpu_gb": round(torch.cuda.max_memory_allocated() / 1e9, 3),
         "prompt_chars": len(prompt), "output_chars": len(raw), "mode": MODE})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
