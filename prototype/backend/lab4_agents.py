# -*- coding: utf-8 -*-
"""lab4_agents.py -- B 加分：多智能体协作（教材分析 / 分镜师 / 出题人 / 质检员）。

质检员在质量门不过时把草案打回，分镜师按 hint 返工，最多 2 轮；
每一步都写进 agents_log，便于报告引用。
"""
from __future__ import annotations

from courseware import (parse, extract, storyboard, video_script, game_script,
                        quality_gate, compress_points)


def run_agents(text, game_type="quiz_rush", style="standard", theme="starry",
               skin="starry", duration_budget=180, profile=None):
    log = []
    parsed = parse(text) if isinstance(text, str) else text
    knowledge = extract(parsed)
    if profile:
        from courseware import personalize
        knowledge = personalize(knowledge, profile)
    log.append({"role": "教材分析员", "event": "extract",
                "detail": f"{len(knowledge['points'])} 个知识点、"
                          f"{sum(1 for p in knowledge['points'] if p['quiz'].get('stem'))} 道题"})

    story = storyboard(knowledge, style)
    log.append({"role": "分镜师", "event": "storyboard",
                "detail": f"{len(story['scenes'])} 个场景，每个场景带 intent"})
    video = video_script(story, knowledge, style, theme)
    log.append({"role": "视频脚本", "event": "video_script",
                "detail": f"{video['frames']} 帧 / {video['est_seconds']} 秒"})
    game = game_script(knowledge, game_type, skin)
    log.append({"role": "出题人", "event": "game_script",
                "detail": f"{game['game_type']}，{game['item_count']} 题 / {game['pair_count']} 对"})

    wf = {"options": {"game_type": game_type, "style": style, "theme": theme,
                      "skin": skin, "duration_budget": duration_budget},
          "courseware": {"title": parsed["title"], "chars": parsed["chars"],
                         "sections": len(parsed["sections"])},
          "knowledge": knowledge, "storyboard": story, "video": video,
          "game": {k: v for k, v in game.items() if k != "html"},
          "game_html": game["html"]}
    wf["qa"] = quality_gate(wf)

    rounds = 1
    while wf["qa"]["fails"] and rounds <= 2:
        fails = [c for c in wf["qa"]["checks"] if c["status"] == "fail"]
        log.append({"role": "质检员", "event": "reject", "round": rounds,
                    "score": wf["qa"]["score"], "fails": [c["id"] for c in fails],
                    "hint": fails[0]["hint"] if fails else ""})
        knowledge = dict(knowledge)
        knowledge["points"] = compress_points(knowledge["points"])
        story = storyboard(knowledge, style)
        video = video_script(story, knowledge, style, theme)
        game = game_script(knowledge, game_type, skin)
        wf.update({"knowledge": knowledge, "storyboard": story, "video": video,
                   "game": {k: v for k, v in game.items() if k != "html"},
                   "game_html": game["html"]})
        wf["qa"] = quality_gate(wf)
        rounds += 1
        log.append({"role": "分镜师", "event": "rework", "round": rounds - 1,
                    "detail": "按 hint 压缩要点（≤35 字/场景）后重新送检",
                    "score": wf["qa"]["score"]})

    log.append({"role": "质检员", "event": "accept" if not wf["qa"]["fails"] else "give_up",
                "score": wf["qa"]["score"],
                "detail": "通过" if not wf["qa"]["fails"] else "仍不通过，终止"})
    wf["agents"] = log
    wf["rounds"] = rounds
    return {"workflow": wf, "agents": log, "rounds": rounds}
