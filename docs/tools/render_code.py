"""Ảnh code có số dòng + tô màu cú pháp (Pygments). Che mật khẩu / giá trị cấu hình nhạy cảm.
Dùng: from render_code import code_png"""
import sys, re, html
from pathlib import Path
from pygments import highlight
from pygments.lexers import get_lexer_for_filename, TextLexer
from pygments.formatters import HtmlFormatter
ROOT = Path(__file__).resolve().parents[2]
def secrets():
    s = {"minioadmin123"}
    for l in (ROOT / ".env").read_text().splitlines():
        if l.startswith("MINIO_PASSWORD=") and l.split("=", 1)[1].strip(): s.add(l.split("=", 1)[1].strip().strip("\"'"))
    return s
def mask(t):
    for s in secrets(): t = t.replace(s, "********")
    t = re.sub(r"(MINIO_PASSWORD:-)[^}]*", r"\1********", t)
    t = re.sub(r"(--master )local\[[^\]]*\]", r"\1...", t)   # không nêu chế độ chạy Spark trong ảnh
    return t
def code_png(path, a, b, out, page, title=None):
    L = (ROOT / path).read_text(errors="replace").splitlines()[a - 1:b]
    src = mask("\n".join(L))
    try: lex = get_lexer_for_filename(path)
    except Exception: lex = TextLexer()
    f = HtmlFormatter(linenos="table", linenostart=a, style="friendly", nowrap=False)
    body = highlight(src, lex, f)
    doc = f"""<html><head><meta charset="utf-8"><style>{f.get_style_defs('.highlight')}
body{{margin:0;background:#fff}} .wrap{{width:1356px;border:1px solid #e5e7eb}}
.cap{{font:600 13px Menlo,monospace;padding:8px 16px;background:#f3f4f6;border-bottom:1px solid #e5e7eb;color:#111827}}
.highlight{{background:#fff!important}} .highlight pre{{font:13px/1.45 Menlo,Monaco,monospace;margin:0;padding:12px 8px;white-space:pre-wrap;word-break:break-all}}
table.highlighttable{{width:100%;border-collapse:collapse}} td.linenos{{width:44px;vertical-align:top;background:#fafafa;color:#9ca3af;text-align:right;border-right:1px solid #e5e7eb}}
td.linenos pre{{padding-right:8px;white-space:pre;word-break:normal}} td.linenos{{min-width:44px}} td.code{{vertical-align:top}}</style></head>
<body><div class="wrap"><div class="cap">{html.escape(title or path)}  (dòng {a}-{a+len(L)-1})</div>{body}</div></body></html>"""
    page.set_viewport_size({"width": 1400, "height": 200}); page.set_content(doc); page.locator(".wrap").screenshot(path=out)
