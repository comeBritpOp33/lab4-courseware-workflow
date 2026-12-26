# 实验四　课件工作流：课件 → 讲解视频 + 学习游戏

一条可复现的六段工作流，外加一段返修回路：

parse → extract → storyboard → video_script → game_script → quality_gate → repair

## 一键复现

```bash
cd prototype/backend
python workflow_run.py --build-game            # 生成 workflow.json / props.json / 游戏 HTML
python workflow_run.py --courseware ../../docs/labs/lab4/课件/线性代数_矩阵与变换.md --build-game
python workflow_run.py --ab --out ../../docs/labs/lab4/实测数据/workflow_ab   # 基线 vs 我的

cd ../remotion
npm install            # pnpm install --registry=https://registry.npmmirror.com
node node_modules/@remotion/cli/remotion-cli.js render src/index.js LearningVideo \
     out/courseware.mp4 --props=out/props.json --concurrency=4
```

## 关键文件

| 文件 | 作用 |
|---|---|
| `prototype/backend/courseware.py` | 六段工作流 + quality_gate + repair（纯函数，可单独测试） |
| `prototype/backend/workflow_run.py` | 命令行入口：`--build-game` / `--ab` / `--style` / `--game-type` |
| `prototype/remotion/` | Remotion 工程：videoProps.js 常量、scenes.jsx 四类场景、LearningVideo.jsx 时间线 |
| `docs/labs/lab4/课件/` | 示例课件与自备课件（各 4 个知识点） |
| `docs/labs/lab4/实测数据/` | tables.json、workflow_ab 基线数据 |
| `docs/labs/lab4/产物/` | workflow.json、props.json、courseware_game.html、courseware.mp4 |

## 实测数字（本机 2026-12-26）

- 示例课件：889 字，4 个知识点、4 道题；`standard` 2310 帧 = 77.0 秒；`speed` 1110 帧、`quiz` 1470 帧
- 基线（不复写不返修）：qa 80（reading_speed fail），讲解最大 9.00 字/秒
- 本文工作流：qa 100（0 fail 0 warn），讲解 2.57–3.86 字/秒；返修 1 轮 80 → 100
- MP4：2310 帧 / 77 秒 / 3.59 MB（1280×720、30fps、concurrency=4）
- 游戏：5 玩法 × 4 皮肤，单文件约 9.2–9.5 KB，0 外链，440 px 可操作
- 坏样本（3 选项 + answer=5 + 要点超长）：reading_speed、quiz_valid 均 fail，得分 60


## 加分题（A–D，合计 +10 封顶）

`ash
# A 个性化（按掌握度跳过/排序/定难度）
python workflow_run.py --profile ../../docs/labs/lab4/实测数据/learner_profile.json
# B 多智能体（教材分析/分镜师/出题人/质检员，质检打回重做 1 轮）
python workflow_run.py --agents
# C 学习闭环（游戏成绩 → /api/workflow/feedback → learner.json → 下次生成）
python -m uvicorn main:app --port 8000   # 再打开游戏点「提交成绩」
python workflow_run.py --learner u_1001
# D 批量与缓存（3 份课件冷 9.70 ms → 热 4.57 ms）
python workflow_run.py --batch ../../docs/labs/lab4/课件/数据结构_栈与队列.md,../../docs/labs/lab4/课件/线性代数_矩阵与变换.md,../../docs/labs/lab4/课件/数据结构_栈与队列.md
`

E（视频视觉升级）/ F（游戏引擎升级）未做：E 需要 5–10 名同学真实盲评，未收集；加分 A–D 已达 +10 上限。
