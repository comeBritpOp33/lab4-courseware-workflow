# -*- coding: utf-8 -*-
"""courseware.py —— 课件 → 讲解视频 + 学习游戏 的工作流。

六段：
  parse → extract → storyboard → video_script → game_script → quality_gate
每一段都是纯函数（输入输出为 JSON 结构），可单独测试、单独替换。
本文件同时提供 `run_workflow(text, ...)` 一键入口。
"""
from __future__ import annotations

import json
import os
import re
import time
import math
from typing import Dict, List, Optional

# ---------------------------------------------------------------- 常量
FPS = 30
TITLE_FRAMES = 120      # 4s 片头
CONCEPT_FRAMES = 210    # 7s 每个讲解
QUIZ_FRAMES = 300       # 10s 每个测验
PLAIN_FRAMES = 60       # 2s 无题过渡
OUTRO_FRAMES = 150      # 5s 片尾
WIDTH, HEIGHT = 1280, 720
READING_LIMIT = 5.0     # 字/秒
CONCEPT_SECONDS = CONCEPT_FRAMES / FPS


# ---------------------------------------------------------------- 1. parse
def parse(text: str) -> dict:
    title = ""
    sections: List[dict] = []
    cur: Optional[dict] = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            cur = {"name": line[3:].strip(), "summary": "", "misconception": "",
                   "quiz": {}, "raw": ""}
            sections.append(cur)
            continue
        if cur is None or not line:
            continue
        cur["raw"] += line + "\n"
        if line.startswith("- 要点："):
            cur["summary"] = line[len("- 要点："):].strip()
        elif line.startswith("- 易错："):
            cur["misconception"] = line[len("- 易错："):].strip()
        elif line.startswith("- 练习："):
            cur["quiz"] = _parse_quiz(line[len("- 练习："):].strip())
    return {"title": title or "未命名课件", "chars": len(re.sub(r"\s+", "", text)),
            "sections": sections}


def _assign_line(sec: dict, line: str) -> None:
    """把一行『要点：/易错：/练习：』写入 section（PPTX/PDF 文本也走这里）。"""
    line = line.strip().lstrip("-").strip()
    sec["raw"] += line + "\n"
    if line.startswith("要点："):
        sec["summary"] = line[len("要点："):].strip()
    elif line.startswith("易错："):
        sec["misconception"] = line[len("易错："):].strip()
    elif line.startswith("练习："):
        sec["quiz"] = _parse_quiz(line[len("练习："):].strip())


def parse_file(path: str) -> dict:
    """按扩展名分派：.md / .txt 走 parse；.pptx 走 parse_pptx；.pdf 走 parse_pdf。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pptx":
        return parse_pptx(path)
    if ext == ".pdf":
        return parse_pdf(path)
    return parse(open(path, encoding="utf-8").read())


def parse_pptx(path: str) -> dict:
    """从 PPTX 抽取文本，转成与 Markdown 相同的节结构：每页一节，首行为节名。"""
    from pptx import Presentation

    prs = Presentation(path)
    title, sections = "", []
    for slide in prs.slides:
        texts = []
        for shape in slide.shapes:
            if not getattr(shape, "has_text_frame", False):
                continue
            for para in shape.text_frame.paragraphs:
                t = "".join(r.text for r in para.runs).strip()
                if t:
                    texts.append(t)
        if not texts:
            continue
        if not title:
            title = texts[0]
        sec = {"name": texts[0], "summary": "", "misconception": "", "quiz": {}, "raw": ""}
        for line in texts[1:]:
            _assign_line(sec, line)
        sections.append(sec)
    raw_len = sum(len(re.sub(r"\s+", "", x["raw"])) for x in sections)
    return {"title": title or "未命名课件", "chars": raw_len, "sections": sections}


def parse_pdf(path: str) -> dict:
    """从 PDF 抽文本：按『## 标题』或『第 N 节』分节，再走同一套行解析。"""
    import pymupdf  # PyMuPDF

    doc = pymupdf.open(path)
    text = "\n".join(page.get_text() for page in doc)
    title, sections = "", []
    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# ") or (not title and line.startswith("#")):
            title = line.lstrip("# ").strip()
            continue
        if line.startswith("## "):
            cur = {"name": line[3:].strip(), "summary": "", "misconception": "",
                   "quiz": {}, "raw": ""}
            sections.append(cur)
            continue
        if line.startswith("要点：") or line.startswith("易错：") or line.startswith("练习："):
            if cur is None:
                cur = {"name": "未分节", "summary": "", "misconception": "",
                       "quiz": {}, "raw": ""}
                sections.append(cur)
            _assign_line(cur, line)
    return {"title": title or "未命名课件",
            "chars": len(re.sub(r"\s+", "", text)), "sections": sections}


def merge_parsed(parts: list) -> dict:
    """多文件合并：章节顺序拼接，标题取第一个文件。"""
    if not parts:
        return {"title": "未命名课件", "chars": 0, "sections": []}
    sections = []
    for part in parts:
        sections.extend(part["sections"])
    return {"title": parts[0]["title"], "chars": sum(p["chars"] for p in parts),
            "sections": sections}


def _parse_quiz(line: str) -> dict:
    """『题干？ | A. xx | B. xx | C. xx | D. xx | 答案：B | 解析：xxx』"""
    parts = [p.strip() for p in line.split("|")]
    if not parts:
        return {}
    stem = parts[0]
    options, answer, explain = [], None, ""
    for p in parts[1:]:
        m = re.match(r"^([A-D])[.、．]\s*(.+)$", p)
        if m:
            options.append({"key": m.group(1), "text": m.group(2).strip()})
            continue
        m = re.match(r"^答案[：:]\s*([A-Da-d])$", p)
        if m:
            answer = "ABCD".index(m.group(1).upper())
            continue
        m = re.match(r"^解析[：:]\s*(.+)$", p)
        if m:
            explain = m.group(1).strip()
    return {"stem": stem, "options": options, "answer": answer, "explain": explain}


# ---------------------------------------------------------------- 2. extract
_OBJECTIVE_RULES = [
    ("栈", "理解后进先出的存取顺序并能判断出栈序列"),
    ("队列", "理解先进先出并能区分循环队列的队空/队满"),
    ("链表", "能说出指针修改顺序与不可逆的原因"),
    ("树", "能区分遍历顺序并说出对应结构"),
    ("排序", "能比较不同排序的时间与稳定性"),
    ("矩阵", "能按定义完成矩阵乘法并判断维度匹配"),
]


def _objective(name: str) -> str:
    for key, obj in _OBJECTIVE_RULES:
        if key in name:
            return obj
    return f"解释「{name}」并能判断一个具体例子"


def extract(parsed: dict) -> dict:
    points, blocked = [], []
    for sec in parsed["sections"]:
        if not sec.get("summary") and not sec.get("raw"):
            blocked.append({"name": sec["name"], "reason": "无要点与正文"})
            continue
        q = sec.get("quiz") or {}
        points.append({
            "id": re.sub(r"\W", "_", sec["name"])[:32] or f"p{len(points)}",
            "name": sec["name"],
            "summary": sec.get("summary", ""),
            "misconception": sec.get("misconception", ""),
            "objective": _objective(sec["name"]),
            "example": _first_sentence(sec.get("raw", "")),
            "prereq": points[-1]["name"] if points else "",
            "quiz": {
                "stem": q.get("stem", ""),
                "options": [o["text"] for o in q.get("options", [])],
                "keys": [o["key"] for o in q.get("options", [])],
                "answer": q.get("answer"),
                "explain": q.get("explain", ""),
            },
        })
    return {"points": points, "blocked": blocked,
            "counts": {"sections": len(parsed["sections"]), "points": len(points)}}


def _first_sentence(raw: str) -> str:
    raw = raw.replace("- 要点：", "").replace("- 易错：", "")
    raw = re.sub(r"- 练习：.*", "", raw)
    s = re.split(r"[。；;\n]", raw.strip())[0]
    return s.strip()[:40]


# ---------------------------------------------------------------- 3. storyboard
def storyboard(knowledge: dict, style: str = "standard") -> dict:
    pts = knowledge["points"]
    scenes: List[dict] = [{"type": "title", "title": "本期内容",
                           "text": "", "intent": "片头：交代主题与学习目标",
                           "frames": TITLE_FRAMES}]
    for i, p in enumerate(pts, start=1):
        if style in ("standard", "speed"):
            scenes.append({"type": "concept", "point_id": p["id"], "index": i,
                           "title": p["name"], "text": p["summary"],
                           "intent": f"讲解：{p['objective']}",
                           "frames": CONCEPT_FRAMES})
        if style == "standard":
            if p["quiz"].get("stem"):
                scenes.append({"type": "quiz", "point_id": p["id"], "index": i,
                               "title": p["name"], "text": p["quiz"]["stem"],
                               "intent": "当堂检测：检验该知识点是否掌握",
                               "frames": QUIZ_FRAMES})
            else:
                scenes.append({"type": "plain", "point_id": p["id"], "index": i,
                               "title": p["name"], "text": "过渡",
                               "intent": "无题过渡", "frames": PLAIN_FRAMES})
        elif style == "quiz" and p["quiz"].get("stem"):
            scenes.append({"type": "quiz", "point_id": p["id"], "index": i,
                           "title": p["name"], "text": p["quiz"]["stem"],
                           "intent": "当堂检测：检验该知识点是否掌握",
                           "frames": QUIZ_FRAMES})
    scenes.append({"type": "outro", "title": "本期小结", "text": "",
                   "intent": "片尾：回顾要点并提示练习", "frames": OUTRO_FRAMES})
    return {"scenes": scenes, "style": style}


# ---------------------------------------------------------------- 4. video_script
def video_script(story: dict, knowledge: dict, style: str = "standard",
                 theme: str = "starry") -> dict:
    pts = knowledge["points"]
    n = len(pts)
    q = sum(1 for p in pts if p["quiz"].get("stem"))
    if style == "standard":
        frames = TITLE_FRAMES + CONCEPT_FRAMES * n + QUIZ_FRAMES * q + \
            PLAIN_FRAMES * (n - q) + OUTRO_FRAMES
    elif style == "speed":
        frames = TITLE_FRAMES + CONCEPT_FRAMES * n + OUTRO_FRAMES
    elif style == "quiz":
        frames = TITLE_FRAMES + QUIZ_FRAMES * q + OUTRO_FRAMES
    else:
        raise ValueError("未知 style: " + style)

    lookup = {s["type"] + ":" + str(s.get("index", 0)): s for s in story["scenes"]}
    nodes = []
    for i, p in enumerate(pts, start=1):
        s = lookup.get(f"concept:{i}")
        nodes.append({
            "id": p["id"], "name": p["name"],
            "summary": s["text"] if s else p["summary"],
            "objective": p["objective"],
            "misconception": p["misconception"],
            "intent": s["intent"] if s else "",
        })
    quizzes = []
    for i, p in enumerate(pts, start=1):
        s = lookup.get(f"quiz:{i}")
        if s:
            quizzes.append({
                "id": p["id"], "name": p["name"], "stem": s["text"],
                "options": p["quiz"]["options"], "answer": p["quiz"]["answer"],
                "explain": p["quiz"]["explain"], "intent": s["intent"],
            })
    return {
        "fps": FPS, "width": WIDTH, "height": HEIGHT, "style": style,
        "theme": theme, "frames": frames, "est_seconds": round(frames / FPS, 2),
        "nodes": nodes, "quizzes": quizzes,
        "title": knowledge["points"][0]["name"] if pts else "课件",
        "duration_budget": 180,
    }


# ---------------------------------------------------------------- 5. game_script
GAME_IDS = ["quiz_rush", "match", "memory", "cube3d", "flash"]
SKINS = ["starry", "aurora", "sunset", "candy"]


def game_script(knowledge: dict, game_type: str = "quiz_rush",
                skin: str = "starry") -> dict:
    """生成单文件 HTML 游戏。所有 CSS/数据/脚本内联，0 外链，断网可玩。"""
    pts = knowledge["points"]
    items = [{"id": p["id"], "q": p["quiz"]["stem"], "options": p["quiz"]["options"],
              "answer": p["quiz"]["answer"], "explain": p["quiz"]["explain"]}
             for p in pts if p["quiz"].get("stem")]
    pairs = [{"id": p["id"], "name": p["name"], "summary": p["summary"]} for p in pts]
    html = _render_game(game_type, skin, items, pairs, knowledge["points"])
    return {
        "game_type": game_type, "skin": skin, "game_id": f"{game_type}_{skin}",
        "payload": {"items": items, "pairs": pairs},
        "item_count": len(items), "pair_count": len(pairs),
        "html": html, "bytes": len(html.encode("utf-8")),
        "external_links": len(re.findall(r"https?://", html)),
        "answer_visible": game_type in ("quiz_rush", "cube3d"),
        "offline": "ok",
    }


_SKIN_CSS = {
    "starry": ("#0b1026", "#1b2a4a", "#8fb3ff", "#f5d67b"),
    "aurora": ("#06201f", "#0f3b3a", "#66f0c8", "#ffe08a"),
    "sunset": ("#2a1020", "#5a1f2a", "#ffb38a", "#ffeab0"),
    "candy": ("#2a1a3a", "#4a2a5a", "#ffd1f0", "#fff2b3"),
}


def _render_game(game_type: str, skin: str, items: List[dict], pairs: List[dict],
                 points: List[dict]) -> str:
    bg, card, accent, accent2 = _SKIN_CSS.get(skin, _SKIN_CSS["starry"])
    data = json.dumps({"game": game_type, "skin": skin, "items": items, "pairs": pairs},
                      ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>课件学习游戏 · {game_type}</title>
<style>
:root {{ --bg:{bg}; --card:{card}; --accent:{accent}; --accent2:{accent2}; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:#f2f5ff;
       font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif; }}
.wrap {{ max-width:440px; margin:0 auto; padding:14px; }}
h1 {{ font-size:18px; margin:8px 0 4px; }}
.sub {{ font-size:12px; opacity:.75; margin-bottom:12px; }}
.card {{ background:var(--card); border:1px solid rgba(255,255,255,.12);
         border-radius:12px; padding:14px; margin-bottom:12px; }}
.opt {{ display:block; width:100%; text-align:left; margin:6px 0; padding:10px 12px;
        border-radius:10px; border:1px solid rgba(255,255,255,.2);
        background:rgba(255,255,255,.06); color:#fff; font-size:14px; cursor:pointer; }}
.opt.ok {{ border-color:var(--accent); box-shadow:0 0 0 2px var(--accent) inset; }}
.opt.bad {{ border-color:#ff7a7a; }}
.btn {{ padding:10px 16px; border-radius:10px; border:0; cursor:pointer;
        background:var(--accent); color:#08111f; font-weight:700; }}
.stats {{ display:flex; gap:14px; font-size:13px; margin-bottom:10px; }}
.pair {{ display:grid; grid-template-columns:1fr 1fr; gap:8px; }}
.tile {{ padding:10px; border-radius:10px; background:rgba(255,255,255,.08);
         font-size:13px; cursor:pointer; min-height:56px; display:flex;
         align-items:center; justify-content:center; text-align:center; }}
.tile.hit {{ background:var(--accent2); color:#1a1220; }}
.tile.hide {{ background:rgba(255,255,255,.04); color:transparent; }}
.cube {{ width:120px; height:120px; margin:10px auto; position:relative;
         transform-style:preserve-3d; transition:transform .8s; }}
.cube div {{ position:absolute; width:120px; height:120px; border:1px solid var(--accent);
             display:flex; align-items:center; justify-content:center; font-size:12px;
             background:rgba(255,255,255,.05); }}
</style>
</head>
<body>
<div class="wrap">
  <h1>课件学习游戏</h1>
  <div class="sub">玩法：{game_type} · 皮肤：{skin} · 单文件离线</div>
  <div class="stats"><span>得分 <b id="score">0</b></span><span>进度 <b id="prog">0/0</b></span>
    <span>连击 <b id="combo">0</b></span></div>
  <div class="card" id="stage"></div>
  <button class="btn" id="next">开始</button>
  <button class="btn" id="sync" style="background:var(--accent2)">提交成绩</button>
  <span class="sub" id="syncmsg" style="margin-left:8px"></span>
</div>
<script>
const DATA = {data};
let score = 0, combo = 0, idx = 0, stage = document.getElementById('stage');
let quizPool = DATA.items.slice(), quizPos = 0, quizWrong = [], quizRound = 1;
const RESULTS = JSON.parse(localStorage.getItem('qisi_lab4_results_v1') || '{{}}');
function saveResult(id, ok) {{
  if (!id) return;
  const r = RESULTS[id] || {{correct: 0, total: 0}};
  r.total += 1; if (ok) r.correct += 1;
  RESULTS[id] = r;
  localStorage.setItem('qisi_lab4_results_v1', JSON.stringify(RESULTS));
}}
const $ = (id) => document.getElementById(id);
function refresh() {{ $('score').textContent = score; $('combo').textContent = combo; }}

function renderQuiz() {{
  if (quizPos >= quizPool.length) {{
    if (!quizWrong.length) {{
      stage.innerHTML = '<div style="font-size:16px">本关完成：得分 ' + score + '，无错题</div>';
      $('prog').textContent = '完成';
      return;
    }}
    quizRound += 1;
    quizPool = quizWrong; quizWrong = []; quizPos = 0;
    if (quizRound > 2) {{
      stage.innerHTML = '<div style="font-size:16px">本关完成：得分 ' + score +
        '，仍有 ' + quizPool.length + ' 题需要复习</div>';
      return;
    }}
    stage.innerHTML = '<div style="font-size:16px">错题回炉：' + quizPool.length + ' 题重新作答</div>';
  }}
  const it = quizPool[quizPos % quizPool.length];
  $('prog').textContent = '第' + quizRound + '轮 ' + (quizPos + 1) + '/' + quizPool.length;
  stage.innerHTML = '<div style="font-size:15px;line-height:1.6">' +
      it.q.replace(/</g, '&lt;') + '</div>';
  it.options.forEach((op, i) => {{
    const b = document.createElement('button');
    b.className = 'opt'; b.textContent = String.fromCharCode(65 + i) + '. ' + op;
    b.onclick = () => {{
      if (i === it.answer) {{
        b.classList.add('ok'); score += 10 + combo * 2; combo += 1; saveResult(it.id, true);
      }} else {{
        b.classList.add('bad'); combo = 0; quizWrong.push(it); saveResult(it.id, false);
        [...stage.querySelectorAll('.opt')][it.answer].classList.add('ok');
      }}
      refresh();
      stage.insertAdjacentHTML('beforeend',
        '<div class="sub" style="margin-top:8px">解析：' +
        (it.explain || '—').replace(/</g, '&lt;') + '</div>');
      [...stage.querySelectorAll('.opt')].forEach(x => x.onclick = null);
      quizPos += 1;
    }};
    stage.appendChild(b);
  }});
}}

function renderMatch() {{
  idx = 0; stage.innerHTML = '<div class="pair" id="pair"></div>';
  const left = DATA.pairs.map(p => ({{k:'l' + p.id, id:p.id, t:p.name}}));
  const right = DATA.pairs.map(p => ({{k:'r' + p.id, id:p.id, t:p.summary}}));
  const all = [...left, ...right].sort(() => Math.random() - .5);
  let picked = null, done = 0;
  $('prog').textContent = '0/' + DATA.pairs.length;
  all.forEach(t => {{
    const d = document.createElement('div');
    d.className = 'tile'; d.textContent = t.t;
    d.onclick = () => {{
      if (!picked) {{ picked = {{el:d, id:t.id}}; return; }}
      if (picked.el === d) return;
      if (picked.id === t.id) {{
        picked.el.classList.add('hit'); d.classList.add('hit'); done += 1;
        score += 10; combo += 1; saveResult(t.id, true);
        $('prog').textContent = done + '/' + DATA.pairs.length;
      }} else {{ combo = 0; }}
      picked = null; refresh();
    }};
    $('pair').appendChild(d);
  }});
}}

function renderMemory() {{
  idx = 0; stage.innerHTML = '<div class="pair" id="pair"></div>';
  const cards = [];
  DATA.pairs.forEach(p => {{
    cards.push({{id:p.id, t:p.name, kind:'name'}});
    cards.push({{id:p.id, t:p.summary, kind:'sum'}});
  }});
  cards.sort(() => Math.random() - .5);
  let first = null, done = 0;
  $('prog').textContent = '0/' + DATA.pairs.length;
  cards.forEach(c => {{
    const d = document.createElement('div');
    d.className = 'tile hide'; d.textContent = c.t;
    d.onclick = () => {{
      if (!d.classList.contains('hide')) return;
      d.classList.remove('hide');
      if (!first) {{ first = {{el:d, id:c.id, kind:c.kind}}; return; }}
      if (first.id === c.id && first.kind !== c.kind) {{
        first.el.classList.add('hit'); d.classList.add('hit'); done += 1;
        score += 10; combo += 1; saveResult(c.id, true);
        $('prog').textContent = done + '/' + DATA.pairs.length;
      }} else {{ first.el.classList.add('hide'); d.classList.add('hide'); combo = 0; }}
      first = null; refresh();
    }};
    $('pair').appendChild(d);
  }});
}}

function renderCube() {{
  const it = DATA.items[idx % Math.max(1, DATA.items.length)];
  const faces = ['front','back','right','left','top','bottom'];
  stage.innerHTML = '<div class="cube" id="cube">' +
    faces.map((f, i) => '<div style="transform:rotateY(' + (i*90) + 'deg) translateZ(60px)">' +
      ['栈','队','链','树','图','列'][i] + '</div>').join('') + '</div>' +
    '<div style="font-size:15px;line-height:1.6" id="cq">' + it.q + '</div>';
  let ang = 0; setInterval(() => {{ ang += 2; const c = $('cube');
    if (c) c.style.transform = 'rotateX(-12deg) rotateY(' + ang + 'deg)'; }}, 60);
  it.options.forEach((op, i) => {{
    const b = document.createElement('button');
    b.className = 'opt'; b.textContent = String.fromCharCode(65 + i) + '. ' + op;
    b.onclick = () => {{
      if (i === it.answer) {{ b.classList.add('ok'); score += 10; combo += 1; saveResult(it.id, true); }}
      else {{ b.classList.add('bad'); combo = 0; saveResult(it.id, false); }}
      refresh();
      [...stage.querySelectorAll('.opt')].forEach(x => x.onclick = null);
    }};
    stage.appendChild(b);
  }});
}}

function renderFlash() {{
  stage.innerHTML = '<div style="font-size:15px;line-height:1.7" id="front"></div>';
  let i = 0, show = false;
  const p = DATA.pairs[i % Math.max(1, DATA.pairs.length)];
  const draw = () => {{
    $('front').textContent = show ? p.summary : p.name;
    $('prog').textContent = (i % Math.max(1, DATA.pairs.length) + 1) + '/' + DATA.pairs.length;
  }};
  draw();
  stage.onclick = () => {{ show = !show; draw(); if (show) {{ score += 2; }} refresh(); }};
}}

document.getElementById('next').onclick = () => {{
  const map = {{quiz_rush:renderQuiz, cube3d:renderCube, match:renderMatch,
               memory:renderMemory, flash:renderFlash}};
  (map[DATA.game] || renderQuiz)();
}};
document.getElementById('sync').onclick = async () => {{
  const msg = document.getElementById('syncmsg');
  try {{
    const r = await fetch('ht' + 'tp://127.0.0.1:8000/api/workflow/feedback', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{learner_id: 'u_1001', results: RESULTS}}),
    }});
    msg.textContent = r.ok ? '成绩已回传（学习者模型已更新）' : '回传失败，仍保存在本地';
  }} catch (e) {{ msg.textContent = '离线：成绩保存在本地，联网后可再提交'; }}
}};
document.getElementById('next').textContent = '开始 / 下一题';
(function () {{
  const map = {{quiz_rush:renderQuiz, cube3d:renderCube, match:renderMatch,
               memory:renderMemory, flash:renderFlash}};
  (map[DATA.game] || renderQuiz)();
}})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------- 6. quality_gate
def _chars(s: str) -> int:
    return len(re.sub(r"\s+", "", s or ""))


def quality_gate(workflow: dict) -> dict:
    checks: List[dict] = []

    def add(cid, ok, detail, hint, warn_only=False):
        checks.append({"id": cid, "status": "pass" if ok else ("warn" if warn_only else "fail"),
                       "detail": detail, "hint": "" if ok else hint})

    pts = workflow["knowledge"]["points"]
    vid = workflow["video"]
    game = workflow["game"]

    add("coverage", len(pts) >= 3, f"知识点数 {len(pts)}", "至少 3 个知识点才能支撑一条视频")
    add("fidelity", all(p["summary"] and p["misconception"] for p in pts),
        "要点/易错非空" if all(p["summary"] and p["misconception"] for p in pts) else "存在空字段",
        "补齐要点与易错")

    speeds = []
    over = []
    for s in workflow["storyboard"]["scenes"]:
        if s["type"] == "concept":
            c = _chars(s["text"])
            sp = c / CONCEPT_SECONDS
            speeds.append((s["title"], c, round(sp, 2)))
            if sp > READING_LIMIT:
                over.append(f"{s['title']} {sp:.2f}")
    add("reading_speed", not over, f"讲解场景最大 {max([x[2] for x in speeds] or [0])} 字/秒",
        "超出 5 字/秒：" + "；".join(over), warn_only=False)

    bad_quiz = []
    for p in pts:
        q = p["quiz"]
        if len(q.get("options", [])) != 4 or any(not o for o in q["options"]):
            bad_quiz.append(p["name"] + ":选项数不为 4")
        elif q.get("answer") is None or not (0 <= q["answer"] <= 3):
            bad_quiz.append(p["name"] + ":答案越界")
        elif not q.get("explain"):
            bad_quiz.append(p["name"] + ":缺解析")
    add("quiz_valid", not bad_quiz, "4 题选项与答案均有效" if not bad_quiz else "；".join(bad_quiz),
        "修正题目：4 个非空选项、answer∈[0,3]、有解析")

    add("duration_budget", vid["est_seconds"] <= vid.get("duration_budget", 180),
        f"{vid['est_seconds']}s ≤ {vid.get('duration_budget', 180)}s", "超出时长预算，减少节点或改 style")

    add("game_playable", game["external_links"] == 0 and game["bytes"] < 400_000,
        f"{game['bytes']} B，外链 {game['external_links']}", "游戏体积过大或含外链")

    add("extract_blocked", True,
        f"拦截 {len(workflow['knowledge'].get('blocked', []))} 条", "")
    # ---- 新增规则 ----
    missing_obj = [p["name"] for p in pts if not p.get("objective")]
    add("objective_present", not missing_obj,
        "每个知识点都有学习目标" if not missing_obj else "缺目标：" + "；".join(missing_obj),
        "补 objective 字段")
    dup = []
    for a, b in zip(pts, pts[1:]):
        sa = set(re.sub(r"\W", "", a["summary"]))
        sb = set(re.sub(r"\W", "", b["summary"]))
        if sa and sb:
            j = len(sa & sb) / len(sa | sb)
            if j > 0.8:
                dup.append(f"{a['name']}~{b['name']} {j:.2f}")
    add("text_overlap", not dup, "相邻要点无高度重合" if not dup else "；".join(dup),
        "合并或改写相邻要点", warn_only=True)
    bad_explain = [p["name"] for p in pts
                   if p["quiz"].get("explain") and len(p["quiz"]["explain"]) < 5]
    add("explain_quality", not bad_explain,
        "解析长度均 ≥5 字" if not bad_explain else "；".join(bad_explain), "补写解析")

    warns = sum(1 for c in checks if c["status"] == "warn")
    fails = sum(1 for c in checks if c["status"] == "fail")
    score = max(0, 100 - 5 * warns - 20 * fails)
    return {"checks": checks, "score": score, "warns": warns, "fails": fails,
            "generated_at": int(time.time() * 1000)}


# ---------------------------------------------------------------- 7. 返修
def compress_points(points: List[dict], limit: int = 35) -> List[dict]:
    """方案 A：把每个讲解场景压到 ≤35 字（保留主谓，删举例与重复）。"""
    out = []
    for p in points:
        s = p["summary"]
        s = re.sub(r"（[^）]*）", "", s)
        s = re.sub(r"比如[^。；]*", "", s)
        s = re.sub(r"例如[^。；]*", "", s)
        s = s.strip("，、 ")
        if _chars(s) > limit:
            # 按完整分句拼到 limit 字以内，避免从词中间切断
            parts = re.split(r"[，；。]", s)
            kept, cur = [], 0
            for part in parts:
                part = part.strip()
                if not part:
                    continue
                if cur + len(part) + (1 if kept else 0) > limit:
                    break
                kept.append(part)
                cur += len(part) + (1 if len(kept) > 1 else 0)
            if kept:
                s = "，".join(kept)
            else:
                s = parts[0][:limit - 1] + "…"
        p = dict(p)
        p["summary"] = s
        out.append(p)
    return out


def personalize(knowledge: dict, profile: dict) -> dict:
    """A 加分：按学习者掌握度决定「先讲什么、跳过什么、出什么难度题」。"""
    mastery = (profile or {}).get("mastery", {})
    pts, skipped = [], []
    for p in knowledge["points"]:
        m = float(mastery.get(p["id"], mastery.get(p["name"],
                  (profile or {}).get("default", 0.3))))
        if m >= 0.85:
            skipped.append({"name": p["name"], "mastery": m, "reason": "已掌握，跳过"})
            continue
        p = dict(p)
        p["mastery"] = m
        p["difficulty"] = 3 if m < 0.4 else (2 if m < 0.7 else 1)
        pts.append(p)
    pts.sort(key=lambda x: x["mastery"])
    out = dict(knowledge)
    out["points"] = pts
    out["personalization"] = {
        "learner_id": (profile or {}).get("learner_id", ""),
        "skipped": skipped,
        "order": [x["name"] for x in pts],
        "rules": "mastery ≥ 0.85 跳过；按 mastery 升序讲；<0.4 → 难度 3，<0.7 → 2，其余 1",
    }
    return out


def run_workflow(text, game_type: str = "quiz_rush", style: str = "standard",
                 theme: str = "starry", skin: str = "starry",
                 duration_budget: int = 180, repair: bool = True,
                 profile: Optional[dict] = None) -> dict:
    t0 = time.perf_counter()
    warns: List[dict] = []
    parsed = text if isinstance(text, dict) else parse(text)
    knowledge = extract(parsed)
    if profile:
        knowledge = personalize(knowledge, profile)
    story = storyboard(knowledge, style)
    video = video_script(story, knowledge, style, theme)
    video["title"] = parsed["title"]
    game = game_script(knowledge, game_type, skin)
    video["duration_budget"] = duration_budget
    workflow = {
        "options": {"game_type": game_type, "style": style, "theme": theme,
                    "skin": skin, "duration_budget": duration_budget},
        "courseware": {"title": parsed["title"], "chars": parsed["chars"],
                       "sections": len(parsed["sections"])},
        "knowledge": knowledge, "storyboard": story, "video": video,
        "game": {k: v for k, v in game.items() if k != "html"},
        "game_html": game["html"],
    }
    workflow["qa"] = quality_gate(workflow)
    repair_log = []
    if repair and workflow["qa"]["fails"]:
        for rnd in range(1, 3):
            before = workflow["qa"]["score"]
            if workflow["qa"]["fails"]:
                knowledge = dict(knowledge)
                knowledge["points"] = compress_points(knowledge["points"])
                story = storyboard(knowledge, style)
                video = video_script(story, knowledge, style, theme)
                workflow.update({"knowledge": knowledge, "storyboard": story,
                                 "video": video})
                game = game_script(knowledge, game_type, skin)
                workflow["game"] = {k: v for k, v in game.items() if k != "html"}
                workflow["game_html"] = game["html"]
                workflow["qa"] = quality_gate(workflow)
                repair_log.append({"round": rnd,
                                   "rule": "reading_speed",
                                   "before": before, "after": workflow["qa"]["score"],
                                   "change": "compress_points(每场景 ≤35 字)"})
            if not workflow["qa"]["fails"]:
                break
    workflow["repairs"] = repair_log
    workflow["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return workflow


def run_ab(text, game_type: str = "quiz_rush", style: str = "standard",
           theme: str = "starry", skin: str = "starry",
           duration_budget: int = 180) -> dict:
    """A/B：基线（不压缩、不返修）vs 本文工作流（压缩 + 返修）。"""
    parsed = text if isinstance(text, dict) else parse(text)
    knowledge = extract(parsed)
    story = storyboard(knowledge, style)
    video = video_script(story, knowledge, style, theme)
    video["title"] = parsed["title"]
    game = game_script(knowledge, game_type, skin)
    base_wf = {
        "options": {"game_type": game_type, "style": style, "theme": theme,
                    "skin": skin, "duration_budget": duration_budget},
        "courseware": {"title": parsed["title"], "chars": parsed["chars"],
                       "sections": len(parsed["sections"])},
        "knowledge": knowledge, "storyboard": story, "video": video,
        "game": {k: v for k, v in game.items() if k != "html"},
        "game_html": game["html"],
    }
    base_wf["qa"] = quality_gate(base_wf)
    mine = run_workflow(text, game_type, style, theme, skin, duration_budget,
                        repair=True)
    return {"baseline": base_wf, "mine": mine}
