# -*- coding: utf-8 -*-
"""workflow_run.py —— 命令行入口（含 A/B/C/D 加分能力）。

  python workflow_run.py --build-game
  python workflow_run.py --profile docs/labs/lab4/实测数据/learner_profile.json      # A 个性化
  python workflow_run.py --agents                       # B 多智能体协作（质检打回重做）
  python workflow_run.py --learner u_1001               # C 读取游戏回流的学习者模型
  python workflow_run.py --batch a.md,b.md              # D 批量 + 缓存
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from courseware import (run_workflow, run_ab, parse_file, merge_parsed,  # noqa: E402
                        parse, extract)
from lab4_agents import run_agents  # noqa: E402
import learner as learner_mod  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "workflow_out")
DEFAULT_LEARNER = os.path.join(HERE, "learner.json")


def _load_parsed(spec: str) -> tuple:
    files = [x.strip() for x in spec.split(",") if x.strip()]
    parsed = merge_parsed([parse_file(f) for f in files])
    return parsed, files


def _profile_from_learner(learner_id: str, parsed: dict,
                          learner_path: str = DEFAULT_LEARNER) -> dict:
    knowledge = extract(parsed)
    ids = [p["id"] for p in knowledge["points"]]
    return learner_mod.profile(learner_id, ids, learner_path)


def _cache_key(parsed: dict, opts: dict) -> str:
    payload = json.dumps({"parsed": parsed, "opts": opts}, sort_keys=True,
                         ensure_ascii=False)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _write_outputs(wf: dict, out_dir: str, build_game: bool) -> None:
    os.makedirs(out_dir, exist_ok=True)
    payload = {k: v for k, v in wf.items() if k != "game_html"}
    with open(os.path.join(out_dir, "workflow.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "props.json"), "w", encoding="utf-8") as f:
        json.dump(wf["video"], f, ensure_ascii=False, indent=2)
    if build_game:
        with open(os.path.join(out_dir, "courseware_game.html"), "w",
                  encoding="utf-8") as f:
            f.write(wf["game_html"])


def _summary(wf: dict) -> dict:
    return {
        "points": len(wf["knowledge"]["points"]),
        "frames": wf["video"]["frames"],
        "est_seconds": wf["video"]["est_seconds"],
        "qa_score": wf["qa"]["score"],
        "warns": wf["qa"]["warns"],
        "fails": wf["qa"]["fails"],
        "repairs": wf.get("repairs", []),
        "elapsed_ms": wf.get("elapsed_ms"),
        "personalization": wf["knowledge"].get("personalization"),
        "cache": wf.get("cache", "miss"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--courseware", default=os.path.join(
        r"C:\Users\14697\Documents\deepseek-harness\default-workspace",
        "docs", "labs", "lab4", "课件", "数据结构_栈与队列.md"))
    ap.add_argument("--game-type", default="quiz_rush")
    ap.add_argument("--style", default="standard")
    ap.add_argument("--theme", default="starry")
    ap.add_argument("--skin", default="starry")
    ap.add_argument("--duration-budget", type=int, default=180)
    ap.add_argument("--build-game", action="store_true")
    ap.add_argument("--ab", action="store_true")
    ap.add_argument("--profile", default="")
    ap.add_argument("--learner", default="")
    ap.add_argument("--learner-data", default=DEFAULT_LEARNER)
    ap.add_argument("--agents", action="store_true")
    ap.add_argument("--batch", default="")
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    # ---------------- D：批量 + 缓存 ----------------
    if args.batch:
        specs = [s.strip() for s in args.batch.split(",") if s.strip()]
        cache_dir = os.path.join(DEFAULT_OUT, "cache")
        os.makedirs(cache_dir, exist_ok=True)
        t0 = time.perf_counter()
        rows = []
        for spec in specs:
            parsed, files = _load_parsed(spec)
            opts = {"style": args.style, "theme": args.theme,
                    "game_type": args.game_type, "skin": args.skin}
            key = _cache_key(parsed, opts)
            cpath = os.path.join(cache_dir, key + ".json")
            if os.path.exists(cpath):
                wf = json.load(open(cpath, encoding="utf-8"))
                wf["cache"] = "hit"
            else:
                wf = run_workflow(parsed, args.game_type, args.style, args.theme,
                                  args.skin, args.duration_budget)
                with open(cpath, "w", encoding="utf-8") as f:
                    json.dump(wf, f, ensure_ascii=False)
                wf["cache"] = "miss"
            rows.append({"file": spec, "points": len(wf["knowledge"]["points"]),
                         "frames": wf["video"]["frames"], "qa": wf["qa"]["score"],
                         "cache": wf["cache"], "files": files})
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        print(json.dumps({"batch": len(specs), "elapsed_ms": elapsed, "rows": rows},
                         ensure_ascii=False, indent=2))
        return

    parsed, files = _load_parsed(args.courseware)
    os.makedirs(args.out, exist_ok=True)

    profile = None
    if args.profile:
        profile = json.load(open(args.profile, encoding="utf-8"))
    elif args.learner:
        profile = _profile_from_learner(args.learner, parsed, args.learner_data)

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
            "baseline_score": base["qa"]["score"], "mine_score": mine["qa"]["score"],
            "baseline_warns": base["qa"]["warns"], "mine_warns": mine["qa"]["warns"],
            "baseline_fails": base["qa"]["fails"], "mine_fails": mine["qa"]["fails"],
            "repairs": mine["repairs"],
        }, ensure_ascii=False, indent=2))
        return

    if args.agents:
        res = run_agents(parsed, args.game_type, args.style, args.theme, args.skin,
                         args.duration_budget, profile=profile)
        wf = res["workflow"]
        _write_outputs(wf, args.out, args.build_game)
        with open(os.path.join(args.out, "agents_log.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"rounds": res["rounds"], "agents": res["agents"]}, f,
                      ensure_ascii=False, indent=2)
        print(json.dumps({"rounds": res["rounds"], "qa": wf["qa"]["score"],
                          "agents": res["agents"]}, ensure_ascii=False, indent=2))
        return

    wf = run_workflow(parsed, args.game_type, args.style, args.theme, args.skin,
                      args.duration_budget, profile=profile)
    _write_outputs(wf, args.out, args.build_game)
    print(json.dumps(_summary(wf), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
