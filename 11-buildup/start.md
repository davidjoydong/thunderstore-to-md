## 目的
- 把 thunderstore.io 上的条目转化为本地文件数据。
- 此数据主要放在 Obsidian 笔记软件中。

## 思路
- 用户在 inbox 文件夹下放入条目列表，一般含有 title 和 url
- 通过自动化方案，去浏览器获取更多数据，把数据整理为本地文件

## 本地文件要求
### Obsidian 本地文件记录
用一个文件用来存放 Obsidian 本地文件信息。在使用双链的时候需要用到。
比如，Risk of Rain 2 这个游戏，在 Obsidian 的本地文件为 `雨中冒险 2 Risk of Rain 2.md`。

### 文件名
- 笔记文件名格式： `Mod名称 @Mod上传者 游戏名Mod.md`
  - 三部分用空格分隔，部分内的空格用`_`
  - 案例：
    - inbox：`VibrantVisuals by Groove_Salad | Risk of Rain 2 | Thunderstore https://thunderstore.io/c/riskofrain2/p/Groove_Salad/VibrantVisuals/`
    - `VibrantVisuals @Groove_Salad Risk_of_Rain_2_Mod.md`
- 图标文件 `Mod名称 @Mod上传者 游戏名Mod icon.图片后缀`
  - 图标文件放在文件夹 `icon` 下，icon 文件夹和笔记文件平级
### 文件内部 YAML
```
---
title: Mod名称
list_author: Mod上传者名称
description: 
list_gamemod_tags: 
list_gamemod_tags_thunderstore: 
url_github: 对应的github链接
url_thunderstore: 对应的thunderstore链接
list_mod_for: [[游戏名]]
time_published: First Uploaded 时间
icon: [[图标文件名]]
---
```

## 文档维护


## 搭建
- 搭建过程中，使用 Skill `grill-me`。


## 工作流程
见根目录 `README.md`。入口：`python3 run.py`。


