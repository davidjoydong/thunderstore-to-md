# README
## 游客注意
- 本项目虽然公开，但是仅供参考、交流、学习，不适合直接拿来使用。
  - 原因：
    - 本项目高度符合作者个人使用场景。不一定符合他人。
- 下面 “# AI Document” Heading 下的全部内容为 AI 生成。

## 项目目的
- 自动生成规范化的 Obsidian markdown 笔记，笔记内容为 thunderstore.io 上的 mod 条目。
  - 把 Thunderstore 条目列表转成本地笔记文件和图标。
- 练习使用 Vibe Coding

## 工作流程&使用方式
- 准备
  - 在 `00-inbox` 文件夹中放入一个 markdown 文件，里面放好待处理 mod 列表
  - 注意 `00-inbox` 只能放一个文件
- 触发
  - 手动运行脚本 `python3 run.py`
  - 让 agent 运行
- 运行结果
  - `01-output` 文件夹存放了处理结果，正常使用即可。
  - `10-archived` 文件夹会完整保存本次流程中的文件。

# AI Document

把 Thunderstore 条目列表转成本地笔记文件和图标。本项目**只生成文件**，不读写你的 Obsidian 库；生成后请从 `01-output` 手动拷走。

最初想法见 `11-buildup/start.md`。决策过程见 `11-buildup/grilling.md`。

## 怎么跑

在仓库根目录执行（不要加参数）：

```bash
python3 run.py
```

人和 Agent 都只用这一条命令。需要 Python 3，无第三方依赖。

工作目录按 `run.py` 所在目录计算，所以即使当前目录不是仓库根，只要执行的是这份 `run.py` 也可以。

## 一次运行做什么

1. 读取 `00-inbox` 里**恰好一个** `.md` 待处理列表
2. 按 URL 请求 Thunderstore API，下载图标
3. 用 URL 里的 community slug 查 `12-config/game-map.md`
4. 写入 `01-output/`（笔记）和 `01-output/icon/`（图标）。**开跑不清空**；同名文件覆盖
5. 成功的条目从 inbox 列表删除；全部成功则删除该 md
6. 在 `10-archived/<inbox 文件名>/` 平铺放入：
   - 待处理列表 md：第一次开跑写入完整快照，失败重跑不再改
   - 本流程写出的笔记和 `icon/`
   - `report.md`：本轮成功/失败摘要

终端会打印同样一份摘要。

## inbox 规则

- `00-inbox` 里必须恰好 1 个 `.md`。0 个：没事做。2 个或更多：拒绝跑。
- 一行一条，Markdown 列表：

```md
- DropinMultiplayer by niwith | Risk of Rain 2 | Thunderstore https://thunderstore.io/c/riskofrain2/p/niwith/DropinMultiplayer/
```

- URL 必须是 `https://thunderstore.io/c/{community}/p/{author}/{mod}/` 这种带社区的地址。
- 空行和 `#` 开头的注释会忽略。

## 映射表

路径：`12-config/game-map.md`

```md
- riskofrain2 | Risk of Rain 2 | 雨中冒险 2 Risk of Rain 2
```

三列：community slug | 英文游戏名 | 你库里的游戏笔记文件名（不含 `.md`）。

只按 URL 的 community slug 匹配。缺映射的条目会失败并留在 inbox。人可以改这个文件，也可以让 Agent 追加一行。

## 生成的笔记

文件名：`Mod名称 @上传者 游戏名_Mod.md`（部分内空格变 `_`）。

图标：`01-output/icon/` 下同名加 ` icon.后缀`。`01-output` 会累积历次产出，同名则覆盖成这次抓到的内容。

YAML 含 title、作者、描述、`list_gamemod_tags`（留空，给你自己写）、`list_gamemod_tags_thunderstore`（API 抓到的标签）、GitHub、Thunderstore、游戏双链、首次上传、图标双链。正文一级标题是 mod 名，下面是 description。

- 没有 GitHub 或 description：仍成功，字段留空。
- 没有图标 URL 或下载失败：这条失败。

## 归档

文件夹名用 inbox 文件名去掉 `.md`，例如 `00-inbox/202608151456.md` → `10-archived/202608151456/`。不再按开跑时间戳建文件夹。

里面不再分 `inbox/`、`output/`，列表、笔记、`icon/`、`report.md` 都直接放在这个文件夹里。

同一文件名再跑：

- 该命名链上最新文件夹的上次 `report.md` 有失败（或没有可读的报告）→ 同一流程重跑，更新这个文件夹（新成功的写入，旧成功的留下，列表 md 不改）
- 上次全部成功 → 当作新列表，建 `…-2`、`…-3`
- 旧的时间戳归档（里面有 `inbox/` 和 `output/` 子目录）不会被更新；若文件名撞上，会改用后缀文件夹

## 退出码

| 码 | 含义 |
| --- | --- |
| 0 | 没事做，或全部成功 |
| 1 | 有条目失败（其余成功的已写出） |
| 2 | 拒绝运行（inbox 不是恰好 1 个 md，或传了参数） |

失败原因看终端和这次归档里的 `report.md`，不要写回 inbox 列表。

## 给 Agent

- 只运行 `python3 run.py`，不要手写笔记文件。
- 不要访问或修改用户的 Obsidian 库。
- 补游戏映射：在 `12-config/game-map.md` 追加一行，再让用户重跑。
- 结果以终端输出和 `10-archived/<inbox 文件名>/report.md` 为准。
