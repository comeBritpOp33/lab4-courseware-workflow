# -*- coding: utf-8 -*-
"""learner.py -- C 加分：学习者模型（掌握度由游戏成绩累积）与数据表。"""
from __future__ import annotations

import json
import os
import time

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "learner.json")


def load(path: str = DEFAULT_PATH) -> dict:
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            pass
    return {}


def save(data: dict, path: str = DEFAULT_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _mastery(correct: int, total: int) -> float:
    """0.30 起步，答对 +0.15、答错 -0.10，夹在 [0.05, 0.95]。"""
    return round(max(0.05, min(0.95, 0.30 + 0.15 * correct - 0.10 * (total - correct))), 2)


def record(learner_id: str, node: str, correct: int, total: int,
           path: str = DEFAULT_PATH) -> dict:
    data = load(path)
    rows = data.setdefault(learner_id, {"nodes": {}, "records": []})
    row = rows["nodes"].setdefault(node, {"correct": 0, "total": 0})
    row["correct"] += int(correct)
    row["total"] += int(total)
    row["mastery"] = _mastery(row["correct"], row["total"])
    rows["records"].append({"node": node, "correct": int(correct), "total": int(total),
                            "ts": int(time.time() * 1000)})
    rows["records"] = rows["records"][-200:]
    save(data, path)
    return row


def feedback(learner_id: str, results: dict, path: str = DEFAULT_PATH) -> dict:
    """results: {node_id: {correct, total}}（来自游戏端）→ 回写学习者模型。"""
    out = {}
    for node, r in (results or {}).items():
        out[node] = record(learner_id, node, int(r.get("correct", 0)), int(r.get("total", 0)),
                           path)
    return out


def profile(learner_id: str, names: list, path: str = DEFAULT_PATH) -> dict:
    """把节点 id 映射到知识点名称，生成 personalize 需要的 profile。"""
    data = load(path)
    rows = data.get(learner_id, {})
    mastery = {}
    for n in names:
        row = rows.get("nodes", {}).get(n)
        if row:
            mastery[n] = row["mastery"]
    return {"learner_id": learner_id, "mastery": mastery}
