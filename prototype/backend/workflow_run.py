# -*- coding: utf-8 -*-
"""workflow_run.py —— 命令行入口：courseware -> workflow.json / props.json / 游戏 HTML。

用法：
  python workflow_run.py --courseware <md> [--build-game] [--style standard|speed|quiz]
      [--game-type quiz_rush|match|memory|cube3d|flash] [--skin ...] [--theme ...]
      [--out <dir>] [--ab]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from courseware import run_workflow, run_ab, parse_file, merge_parsed  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "workflow_out")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--courseware", default=r"C:\Users\14697\Documents\deepseek-harness\default-workspace\docs\labs\lab4\课件\数据结构_栈与队列.md")
    ap.add_argument("--game-type", default="quiz_rush")
    ap.add_argument("--style", default="standard")
    ap.add_argument("--theme", default="starry")
    ap.add_argument("--skin", default="starry")
    ap.add_argument("--duration-budget", type=int, default=180)
    ap.add_argument("--build-game", action="store_true")
    ap.add_argument("--ab", action="store_true")
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    files = [x.strip() for x in args.courseware.split(",") if x.strip()]
    parsed = merge_parsed([parse_file(f) for f in files])
    os.makedirs(args.out, exist_ok=True)

    if args.ab:
        res = run_ab(parsed, args.game_type, args.style, args.theme, args.skin,
                     args.duration_budget)
        base, mine = res["baseline"], res["mine"]
        with open(os.path.join(args.out, "baseline.json"), "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in base.items() if k != "game_html"}, f,
                      ensure_ascii=False, indent=2)
        for src, name in ((base, "baseline_game.html"), (mine, "mine_game.html")):
            with open(os.path.join(args.out, name), "w", encoding="utf-8") as f:
                f.write(src["game_html"])
        print(json.dumps({
            "baseline_score": base["qa"]["score"],
            "mine_score": mine["qa"]["score"],
            "baseline_warns": base["qa"]["warns"],
            "mine_warns": mine["qa"]["warns"],
            "baseline_fails": base["qa"]["fails"],
            "mine_fails": mine["qa"]["fails"],
            "repairs": mine["repairs"],
        }, ensure_ascii=False, indent=2))
        return

    wf = run_workflow(parsed, args.game_type, args.style, args.theme, args.skin,
                      args.duration_budget)
    payload = {k: v for k, v in wf.items() if k != "game_html"}
    with open(os.path.join(args.out, "workflow.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "props.json"), "w", encoding="utf-8") as f:
        json.dump(wf["video"], f, ensure_ascii=False, indent=2)
    if args.build_game:
        with open(os.path.join(args.out, "courseware_game.html"), "w",
                  encoding="utf-8") as f:
            f.write(wf["game_html"])
    print(json.dumps({
        "points": len(wf["knowledge"]["points"]),
        "frames": wf["video"]["frames"],
        "est_seconds": wf["video"]["est_seconds"],
        "qa_score": wf["qa"]["score"],
        "warns": wf["qa"]["warns"],
        "fails": wf["qa"]["fails"],
        "game_bytes": wf["game"]["bytes"],
        "external_links": wf["game"]["external_links"],
        "repairs": wf["repairs"],
        "elapsed_ms": wf["elapsed_ms"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
