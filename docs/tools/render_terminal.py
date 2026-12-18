"""Dựng ảnh PNG "terminal" nền trắng từ (lệnh, file văn bản).
Dùng: python render_terminal.py "<lệnh>" <file.txt> <ra.png> [--max 45]
Đầu ra quá --max dòng thì giữ đầu + cuối, chèn dòng rút gọn (bản đầy đủ nằm ở file .txt)."""
import sys, html, argparse
from playwright.sync_api import sync_playwright

def build(cmd, text, mx):
    lines = text.rstrip("\n").split("\n")
    if len(lines) > mx:
        h = mx * 2 // 3; t = mx - h
        cut = len(lines) - h - t
        lines = lines[:h] + [f"... (đã rút gọn {cut} dòng) ..."] + lines[-t:]
    body = "$ " + cmd + "\n" + "\n".join(lines)
    return f"""<html><head><meta charset="utf-8"><style>
body{{margin:0;background:#fff}}
pre{{margin:0;padding:18px 22px;font:13px/1.45 Menlo,Monaco,'DejaVu Sans Mono',monospace;color:#1f2937;white-space:pre-wrap;word-break:break-all;width:1356px;background:#fff;border:1px solid #e5e7eb}}
</style></head><body><pre>{html.escape(body)}</pre></body></html>"""

def render(cmd, txtfile, out, mx=45, page=None):
    text = open(txtfile, encoding="utf-8", errors="replace").read()
    doc = build(cmd, text, mx)
    def go(pg):
        pg.set_viewport_size({"width": 1400, "height": 200})
        pg.set_content(doc)
        pg.locator("pre").screenshot(path=out)
    if page is not None:
        go(page); return
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel="chrome")
        except Exception: b = p.chromium.launch()
        ctx = b.new_context(device_scale_factor=1.5, viewport={"width":1400,"height":200})
        go(ctx.new_page()); b.close()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("txt"); ap.add_argument("out"); ap.add_argument("--max", type=int, default=45)
    a = ap.parse_args(); render(a.cmd, a.txt, a.out, a.max)
