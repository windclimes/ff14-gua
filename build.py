#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FF14 瓜田 · 静态站生成器

用法：
    python build.py          生成到 dist/
    python build.py --serve  生成后用本地服务器预览

内容写在 data/*.md，格式见 data/README.md
"""

import argparse
import html
import math
import os
import re
import shutil
import sys
from datetime import date, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
STATIC_DIR = os.path.join(ROOT, "static")
DIST_DIR = os.path.join(ROOT, "dist")

SITE_TITLE = "艾欧泽亚瓜田"
SITE_SUB = "FF14 玩家社区事件记录"

TAGS_FALLBACK = ["绝本", "零式", "团队矛盾", "代练", "RMT", "封号", "招募欺诈", "鸽子", "社死", "其他"]


# ---------------- 解析 ----------------

def parse_md(path):
    """极简 front matter 解析：--- 之间的 key: value"""
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"{path} 缺少 front matter（--- 开头结尾）")
    head, body = m.group(1), m.group(2)

    meta = {}
    for line in head.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k] = v

    slug = os.path.splitext(os.path.basename(path))[0]
    meta["slug"] = slug
    meta["body"] = body.strip()
    meta.setdefault("title", slug)
    meta.setdefault("date", "2026-01-01")
    meta.setdefault("server", "未知")
    meta.setdefault("region", "")
    meta.setdefault("radar", [])
    meta.setdefault("radar2", [])
    meta.setdefault("radar2_labels", [])
    meta.setdefault("status", "未回应")
    meta.setdefault("tags", [])
    meta.setdefault("characters", [])
    meta.setdefault("posters", [])
    meta.setdefault("targets", [])
    if not meta["characters"]:
        meta["characters"] = meta["posters"] + meta["targets"]
    meta.setdefault("summary", "")
    return meta


def md_to_html(text):
    """够用的极简 markdown：段落 / 粗体 / 行内代码 / 列表 / 小标题 / 链接"""
    lines = text.splitlines()
    out, in_ul = [], False

    def inline(s):
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
        s = re.sub(r"\[(.+?)\]\((https?://[^\s)]+)\)",
                   r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
        return s

    for ln in lines:
        s = ln.rstrip()
        if not s:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            continue
        if s.startswith("### "):
            if in_ul:
                out.append("</ul>"); in_ul = False
            out.append(f"<h4>{inline(s[4:])}</h4>")
        elif s.startswith("## "):
            if in_ul:
                out.append("</ul>"); in_ul = False
            out.append(f"<h3>{inline(s[3:])}</h3>")
        elif re.match(r"^[-*]\s+", s):
            if not in_ul:
                out.append("<ul>"); in_ul = True
            out.append(f"<li>{inline(re.sub(r'^[-*]\\s+', '', s))}</li>")
        elif re.match(r"^>\s?", s):
            if in_ul:
                out.append("</ul>"); in_ul = False
            out.append(f"<blockquote>{inline(re.sub(r'^>\\s?', '', s))}</blockquote>")
        else:
            if in_ul:
                out.append("</ul>"); in_ul = False
            out.append(f"<p>{inline(s)}</p>")
    if in_ul:
        out.append("</ul>")
    return "\n".join(out)


# ---------------- 模板 ----------------

CSS_LINK = "style.css"

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="stylesheet" href="{css}">
</head>
<body>
<header class="site-head">
  <a class="brand" href="{home}">{site}</a>
  <nav><a href="{home}">全部瓜</a><a href="{root}about">免责与申诉</a></nav>
</header>
<main>
{content}
</main>
<footer class="site-foot">
  <p>{site} · {sub}</p>
  <p>本站只记录公开可查的事实与证据，不评价个人品行。涉及本人内容可申请更正或删除。</p>
  <p><a href="{root}admin">编辑后台</a></p>
</footer>
</body>
</html>
"""

CARD = """<a class="card" href="{root}gua/{slug}" data-tags="{tags}" data-text="{search}">
  <div class="card-top"><span class="date">{date}</span><span class="status s-{stcls}">{status}</span></div>
  <h3>{title}</h3>
  <p class="summary">{summary}</p>
  <div class="tags">{taghtml}</div>
</a>"""


def st_cls(status):
    return {"未回应": "open", "已回应": "replied", "已解决": "done", "存疑": "doubt"}.get(status, "open")


RADAR_LABELS = ["证据强度", "时间跨度", "涉及人数", "影响范围", "信息完整度", "处理进度"]


def radar_svg(values, labels=None, size=400, caption="事件六维 · 仅评事不评人"):
    """六维雷达图（内联 SVG，只评事不评人）"""
    labels = labels or RADAR_LABELS
    vals = []
    for v in values:
        try:
            f = float(v)
        except (TypeError, ValueError):
            f = 0.0
        vals.append(max(0.0, min(5.0, f)))
    while len(vals) < 6:
        vals.append(0.0)
    vals = vals[:6]

    H = size + 36
    cx, cy = size / 2.0, size * 0.47
    rmax = size * 0.255
    lr = rmax * 1.34
    n = 6
    ang = [math.radians(-90 + i * 360.0 / n) for i in range(n)]

    def pt(i, r):
        return cx + r * math.cos(ang[i]), cy + r * math.sin(ang[i])

    GOLD, GOLD_DIM, AETHER = "#d9b96a", "#4d452c", "#7fc7e8"
    out = [f'<svg viewBox="0 0 {size} {H}" xmlns="http://www.w3.org/2000/svg" '
           f'style="max-width:{size}px;width:100%;height:auto;display:block;margin:0 auto">',
           f'<rect width="{size}" height="{H}" fill="#161d2e" rx="6"/>']

    for k in range(1, 6):
        r = rmax * k / 5.0
        pts = " ".join(f"{pt(i, r)[0]:.1f},{pt(i, r)[1]:.1f}" for i in range(n))
        out.append(f'<polygon points="{pts}" fill="none" stroke="{GOLD_DIM}" stroke-width="0.8" '
                   f'opacity="{0.35 + 0.08 * k:.2f}"/>')

    for i in range(n):
        x, y = pt(i, rmax)
        out.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{x:.1f}" y2="{y:.1f}" '
                   f'stroke="{GOLD_DIM}" stroke-width="0.8" opacity="0.55"/>')

    dpts = [pt(i, rmax * vals[i] / 5.0) for i in range(n)]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in dpts)
    out.append(f'<polygon points="{poly}" fill="{GOLD}" fill-opacity="0.22" '
               f'stroke="{GOLD}" stroke-width="2" stroke-linejoin="round"/>')
    for x, y in dpts:
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{GOLD}" '
                   f'stroke="#0d1220" stroke-width="1"/>')

    for i in range(n):
        lx, ly = pt(i, lr)
        c, s = math.cos(ang[i]), math.sin(ang[i])
        if c > 0.25:
            anchor = "start"
        elif c < -0.25:
            anchor = "end"
        else:
            anchor = "middle"
        if s < -0.5:
            name_y, val_y = ly - 15, ly + 1
        elif s > 0.5:
            name_y, val_y = ly + 4, ly + 20
        else:
            name_y, val_y = ly - 6, ly + 9
        out.append(f'<text x="{lx:.1f}" y="{name_y:.1f}" fill="#ece5d3" font-size="13" '
                   f'text-anchor="{anchor}" font-family="Songti SC,SimSun,serif">'
                   f'{html.escape(labels[i])}</text>')
        out.append(f'<text x="{lx:.1f}" y="{val_y:.1f}" fill="{AETHER}" font-size="12" '
                   f'text-anchor="{anchor}" font-family="monospace">{vals[i]:g}/5</text>')

    out.append(f'<text x="{cx:.1f}" y="{H - 12}" fill="#8a7440" font-size="11" '
               f'text-anchor="middle" font-family="Songti SC,SimSun,serif">'
               f'{html.escape(caption)}</text>')
    out.append("</svg>")
    return "".join(out)


def render_index(items, tags):
    cards = []
    for it in items:
        taghtml = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in it["tags"])
        cards.append(CARD.format(
            root="", slug=it["slug"], date=html.escape(it["date"]),
            status=html.escape(it["status"]), stcls=st_cls(it["status"]),
            title=html.escape(it["title"]), summary=html.escape(it["summary"]),
            tags=html.escape(",".join(it["tags"])),
            search=html.escape(it["title"] + " " + it["summary"] + " " + " ".join(it["characters"])),
            taghtml=taghtml,
        ))

    tagbar = "".join(f'<button class="chip" data-tag="{html.escape(t)}">{html.escape(t)}</button>' for t in tags)

    content = f"""
<section class="hero">
  <h1>{SITE_TITLE}</h1>
  <p>{SITE_SUB} · 共 <b>{len(items)}</b> 条</p>
  <input id="q" type="search" placeholder="搜索标题、角色、关键词…" autocomplete="off">
  <div class="chips">{tagbar}<button class="chip chip-all active" data-tag="">全部</button></div>
</section>
<section class="grid" id="grid">
{''.join(cards)}
</section>
<p id="empty" class="empty" hidden>没有匹配的瓜。</p>
<script>
const q = document.getElementById('q');
const grid = document.getElementById('grid');
const cards = [...grid.querySelectorAll('.card')];
const chips = [...document.querySelectorAll('.chip')];
let curTag = '';
function apply() {{
  const kw = q.value.trim().toLowerCase();
  let shown = 0;
  cards.forEach(c => {{
    const tags = (c.dataset.tags || '').split(',');
    const okTag = !curTag || tags.includes(curTag);
    const okKw = !kw || (c.dataset.text || '').toLowerCase().includes(kw);
    const ok = okTag && okKw;
    c.style.display = ok ? '' : 'none';
    if (ok) shown++;
  }});
  document.getElementById('empty').hidden = shown > 0;
}}
q.addEventListener('input', apply);
chips.forEach(ch => ch.addEventListener('click', () => {{
  curTag = ch.dataset.tag;
  chips.forEach(x => x.classList.toggle('active', x === ch));
  apply();
}}));
</script>
"""
    return PAGE.format(title=SITE_TITLE, desc=SITE_SUB, css=CSS_LINK, root="", home="./",
                       site=SITE_TITLE, sub=SITE_SUB, content=content)


def render_detail(it):
    tags = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in it["tags"])
    def side(lst):
        return "、".join(html.escape(x) for x in lst) if lst else "未标注"
    posters = side(it["posters"])
    targets = side(it["targets"])
    chars = "、".join(html.escape(c) for c in it["characters"]) or "—"
    body = md_to_html(it["body"])
    radar_block = ""
    if it.get("radar"):
        radar_block += ('<div class="radar-box">' + radar_svg(it["radar"]) + '</div>')
    if it.get("radar2") and it.get("radar2_labels"):
        radar_block += ('<div class="radar-box meme">'
                        + radar_svg(it["radar2"], labels=it["radar2_labels"][:6], caption="抽象六维 · 纯属玩梗，不含事实评价")
                        + '</div>')

    content = f"""
<article class="detail">
  <a class="back" href="../">← 返回</a>
  <h1>{html.escape(it["title"])}</h1>
  <div class="meta">
    <span>{html.escape(it["date"])}</span>
    <span>{html.escape(it["region"] + " / " + it["server"] if it["region"] else it["server"])}</span>
    <span class="status s-{st_cls(it['status'])}">{html.escape(it["status"])}</span>
  </div>
  <p class="chars">挂人者：<b>{posters}</b></p>
  <p class="chars">被挂者：<b>{targets}</b></p>
  <div class="tags">{tags}</div>
  {radar_block}
  <div class="body">{body}</div>
  <div class="notice">
    <p>本页只记录<b>公开可查的事实与证据</b>，不评价个人品行，不代表对争议的最终判断。</p>
    <p>如你是当事人，认为内容失实或需要更正、删除，请走<a href="../about">申诉通道</a>，我们会在核实后 3 日内处理。</p>
  </div>
</article>
"""
    return PAGE.format(title=it["title"] + " · " + SITE_TITLE, desc=html.escape(it["summary"]) or SITE_TITLE,
                       posters=posters, targets=targets, radar_block=radar_block,
                       css="../" + CSS_LINK, root="../", home="../", site=SITE_TITLE, sub=SITE_SUB, content=content)


ABOUT_BODY = """
<h1>免责声明与申诉</h1>

<h3>这个站在做什么</h3>
<p>记录 FF14 玩家社区中<b>公开可查</b>的争议事件：谁在什么时间做了什么，附证据来源。</p>
<p>不写：人身评价、无证据的定性、未脱敏的私人信息。</p>

<h3>三条内容底线</h3>
<ul>
  <li><b>脱敏</b>：不出现真实姓名、手机号、社交账号、住址；游戏 ID 可按当事人要求打码。</li>
  <li><b>有据</b>：每条事件必须有可核验的证据（公开帖、日志、录像、公告），并标注来源。</li>
  <li><b>留白</b>：当事人有回应权，回应内容同等篇幅刊登。</li>
</ul>

<h3>申诉与删除</h3>
<p>如你是当事人：</p>
<ul>
  <li>认为内容失实 → 提供反证，我们核对后更正并标注「已更正」。</li>
  <li>要求删除 → 说明理由，涉及隐私或未脱敏信息的，<b>我们直接删除，不需要理由充分</b>。</li>
  <li>希望补充回应 → 把回应发来，我们原文刊登。</li>
</ul>
<p>处理时限：收到后 3 个工作日内回复。</p>

<h3>免责</h3>
<p>本站为玩家自发整理，与 Square Enix / 盛趣游戏 无隶属关系，不代表官方立场。</p>
<p>最终以游戏官方处理结果为准。</p>
"""


def render_about():
    content = f'<article class="detail prose">{md_to_html(ABOUT_BODY)}</article>'
    return PAGE.format(title="免责与申诉 · " + SITE_TITLE, desc="免责声明、内容底线与申诉删除通道",
                       css=CSS_LINK, root="", home="./", site=SITE_TITLE, sub=SITE_SUB, content=content)


# ---------------- 主流程 ----------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", action="store_true")
    args = ap.parse_args()

    # 标签：从已有内容自动聚合（按出现次数排序），没有内容时用默认表
    if not os.path.isdir(DATA_DIR):
        sys.exit("找不到 data/ 目录")

    items = []
    for f in sorted(os.listdir(DATA_DIR)):
        if not f.endswith(".md") or f.upper() == "README.MD":
            continue
        try:
            items.append(parse_md(os.path.join(DATA_DIR, f)))
        except ValueError as e:
            print(f"[跳过] {e}")
    items.sort(key=lambda x: x["date"], reverse=True)

    from collections import Counter
    cnt = Counter()
    for it in items:
        for t in it["tags"]:
            if t:
                cnt[t] += 1
    tag_list = [t for t, _ in cnt.most_common()] or list(TAGS_FALLBACK)

    if os.path.isdir(DIST_DIR):
        shutil.rmtree(DIST_DIR)
    os.makedirs(os.path.join(DIST_DIR, "gua"), exist_ok=True)

    open(os.path.join(DIST_DIR, "index.html"), "w", encoding="utf-8").write(render_index(items, tag_list))
    import json
    open(os.path.join(DIST_DIR, "tags.json"), "w", encoding="utf-8").write(json.dumps(tag_list, ensure_ascii=False))
    open(os.path.join(DIST_DIR, "about.html"), "w", encoding="utf-8").write(render_about())
    for it in items:
        open(os.path.join(DIST_DIR, "gua", it["slug"] + ".html"), "w", encoding="utf-8").write(render_detail(it))

    if os.path.isdir(STATIC_DIR):
        for f in os.listdir(STATIC_DIR):
            shutil.copy(os.path.join(STATIC_DIR, f), os.path.join(DIST_DIR, f))

    print(f"生成完成：{len(items)} 条 → {DIST_DIR}")
    print("预览：双击 dist/index.html，或运行 python build.py --serve")

    if args.serve:
        import http.server
        import socketserver
        os.chdir(DIST_DIR)
        with socketserver.TCPServer(("127.0.0.1", 8080), http.server.SimpleHTTPRequestHandler) as httpd:
            print("本地预览： http://127.0.0.1:8080  （Ctrl+C 停止）")
            httpd.serve_forever()


if __name__ == "__main__":
    main()
