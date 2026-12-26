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

支持输入：Markdown / PPTX / PDF，可多文件合并（docs/labs/lab4/scripts/make_pptx.py 生成 PPTX 样例）。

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
- 游戏：5 玩法 × 4 皮肤，单文件约 10.0–10.2 KB（含错题回炉），0 外链，440 px 可操作
- 坏样本（3 选项 + answer=5 + 要点超长）：reading_speed、quiz_valid 均 fail，得分 60
