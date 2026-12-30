# -*- coding: utf-8 -*-
"""Small self-contained visual reports for text, image and point-cloud results.

Pure standard library: inline SVG for classification/regression bars, base64
embedded real image overlays, and links to the runner-produced point-cloud HTML.
No CDN, no JavaScript, no fabricated heatmap.
"""
from __future__ import annotations

import base64
import html
import json
import os

from .contracts import AgentError

_MAX_IMAGE_BYTES = 12 * 1024 * 1024


def _bar(values, width=520, height=180):
    if not values:
        return "<p class='muted'>No numeric metric to plot.</p>"
    labels = list(values)
    nums = [float(values[k]) for k in labels]
    lo = min(0.0, min(nums))
    hi = max(1.0, max(nums))
    bw = width / max(len(nums), 1) * 0.6
    gap = width / max(len(nums), 1)
    parts = []
    for i, (label, value) in enumerate(zip(labels, nums)):
        h = (value - lo) / (hi - lo) * (height - 40) if hi > lo else 0
        x = i * gap + gap * 0.2
        y = height - 20 - h
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#4c78a8"/>'
                     % (x, y, bw, h))
        parts.append('<text x="%.1f" y="%d" font-size="10" text-anchor="middle">%s</text>'
                     % (x + bw / 2, height - 5, html.escape(str(label)[:12])))
        parts.append('<text x="%.1f" y="%.1f" font-size="9" text-anchor="middle">%.4g</text>'
                     % (x + bw / 2, max(10, y - 3), value))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s</svg>'
            % (width, height, width, height, "".join(parts)))


def _confusion_table(metrics):
    conf = metrics.get("confusion") if isinstance(metrics, dict) else None
    if not isinstance(conf, dict) or not conf:
        return ""
    labels = list(conf)
    rows = ["<table><tr><th>gold \\ pred</th>%s</tr>" % "".join("<th>%s</th>" % html.escape(str(x)) for x in labels)]
    for gold in labels:
        cells = []
        for pred in labels:
            value = (conf.get(gold) or {}).get(pred, 0)
            cells.append("<td>%s</td>" % html.escape(str(value)))
        rows.append("<tr><th>%s</th>%s</tr>" % (html.escape(str(gold)), "".join(cells)))
    rows.append("</table>")
    return "".join(rows)


def _image_block(path):
    if not path or not os.path.isfile(path):
        return ""
    if os.path.getsize(path) > _MAX_IMAGE_BYTES:
        return "<p class='muted'>Image omitted: %s exceeds inline size limit.</p>" % html.escape(os.path.basename(path))
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}.get(ext, "png")
    with open(path, "rb") as fh:
        data = base64.b64encode(fh.read()).decode("ascii")
    return '<figure><img alt="%s" src="data:image/%s;base64,%s"><figcaption>%s</figcaption></figure>' % (
        html.escape(os.path.basename(path)), mime, data, html.escape(os.path.basename(path)))


def write_visual_report(payload, out_path, title=None):
    if not isinstance(payload, dict):
        raise AgentError("visual report payload must be an object")
    metrics = payload.get("metrics") or {}
    numeric = {k: v for k, v in metrics.items()
               if isinstance(v, (int, float)) and not isinstance(v, bool)}
    title = title or payload.get("title") or "YueJian evaluation visual report"
    images = "\n".join(_image_block(p) for p in (payload.get("images") or []))
    pointcloud = payload.get("pointcloud_html")
    pc = ""
    if pointcloud and os.path.isfile(pointcloud):
        pc = '<p><a href="%s">point-cloud before/after visualisation</a></p>' % html.escape(pointcloud)
    body = (
        "<!doctype html><html><head><meta charset='utf-8'><title>%s</title>"
        "<style>body{font-family:system-ui,sans-serif;margin:24px;color:#222;background:#fafafa}"
        "table{border-collapse:collapse;margin:12px 0}td,th{border:1px solid #ccc;padding:5px 10px;font-size:12px}"
        "img{max-width:100%%;border:1px solid #ddd}figure{display:inline-block;margin:8px}.muted{color:#666;font-size:13px}</style>"
        "</head><body><h1>%s</h1><p class='muted'>Generated from actual evaluation artifacts; "
        "no synthetic heatmaps or fabricated metrics.</p>%s%s<pre>%s</pre>%s</body></html>" % (
            html.escape(title), html.escape(title), _bar(numeric), _confusion_table(metrics),
            html.escape(json.dumps(metrics, ensure_ascii=False, indent=2)),
            images + pc))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(body)
    return out_path
