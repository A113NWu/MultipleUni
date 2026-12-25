# -*- coding: utf-8 -*-
"""前后端分离的轻量 HTML 模板渲染器。

模板位于 portal/frontend/pages/，只负责把 `<%= 表达式 %>` 替换为渲染结果：
- `<%= expr %>`：输出 Python 表达式的结果（不做转义，沿用页面里显式 escape 的写法）
- `<% include "file.html" %>`：内联另一个模板

业务数据与控制流仍由 Python 准备，模板与样式/脚本全部放在 frontend 目录。
"""

import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGES_DIR = os.path.join(ROOT, "frontend", "pages")
_TAG = re.compile(r"<%(=?)(.*?)%>", re.S)
_loaded = {}


def _parse(name):
    path = os.path.join(PAGES_DIR, name)
    st = os.stat(path)
    ent = _loaded.get(name)
    if ent and ent[0] == st.st_mtime_ns:
        return ent[1]
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    parts = []
    pos = 0
    for m in _TAG.finditer(src):
        if m.start() > pos:
            parts.append(("t", src[pos:m.start()]))
        body = m.group(2).strip()
        if m.group(1):
            parts.append(("e", compile(body, name, "eval")))
        elif body.startswith("include "):
            parts.append(("i", body[8:].strip().strip("\"'")))
        else:
            parts.append(("t", ""))
        pos = m.end()
    if pos < len(src):
        parts.append(("t", src[pos:]))
    _loaded[name] = (st.st_mtime_ns, parts)
    return parts


def render(name, ctx=None, mod_globals=None):
    """渲染 frontend/pages/<name>；ctx 为调用方局部变量，mod_globals 为调用模块全局。"""
    parts = _parse(name)
    env = None
    out = []
    for kind, val in parts:
        if kind == "t":
            out.append(val)
        elif kind == "i":
            out.append(render(val, ctx, mod_globals))
        else:
            if env is None:
                env = dict(mod_globals or {})
                env.update(ctx or {})
                env.setdefault("render", lambda n, c=None, _g=mod_globals: render(n, c, _g))
            out.append(str(eval(val, env)))
    return "".join(out)
