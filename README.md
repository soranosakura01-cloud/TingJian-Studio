# 听笺 V3 · TingJian Studio

**作者　彼岸花未开**　|　Windows x64 · Python 3.11 · [English](README.en.md) · [MIT](LICENSE)

把小说变成可复核的广播剧配音稿。让 AI 用 [drama3-novel Skill](drama3-novel/SKILL.md) 标明谁在说话、哪里应该有脚步、配乐何时进入，再在桌面工作室里选声、调整落点和导出多轨工程。

![听笺工作室打开示例《渡口》](docs/studio.png)

## 先试打标，无需模型或显卡

在仓库根目录运行。下面三条命令只用 Python 标准库。

```powershell
py -3.11 -X utf8 tools/check_script.py examples/bridge.txt
py -3.11 -X utf8 tools/library.py --find 小铜铃
py -3.11 -X utf8 -m unittest discover -s tests -v
```

第一条命令应该报告 6 行正文、3 个角色编号和 4 个声音标记。检查范围包括基础语法、编号、槽名和角色表结构。它不能判断剧情是否合理或某条录音是否合适。

```text
[听笺:广播剧|拟音=100%]
[AMB:街市]
<|speaker:0|>渡口最后一条船就要开了。桥边卖茶的姑娘朝着船夫喊道：
<|speaker:2|>等一下！还有一个人。
[SFX:石板脚步|锚=跑上]
<|speaker:0|>一个男人提着一盏灯，跑上青石桥。
```

角色编号是本章的台词位置。音色编号由同名 [bridge.cast.json](examples/bridge.cast.json) 映射。把音效锚定到“跑上”，重录句子后可重新计算时间。完整示例见 [bridge.txt](examples/bridge.txt)。

## 两种打标路径

1. **在线 AI 或其他智能体**　把整个 `drama3-novel` 目录添加到支持 Skill 的工具，或让它阅读 SKILL.md 及关联文档。提供小说、已确认的角色表和可用槽名。请自行评估原文能否交给外部服务。
2. **本地分析**　按[模型指南](docs/models.md)安装 Qwen3-4B 和 llama-server。在桌面版点「AI 小说」，选择普通 TXT，检查「本地 AI 分角」「自动混音与配乐」，再点「分角预览 → 另存配音稿」。已有带标签的 TXT 请用「打开 TXT」并保留同名角色表。

可直接给智能体的指令如下。

> 按 drama3-novel 处理这章，不改变原文。沿用上章的角色编号和音色。区分发话者与被称呼的人，证据冲突时列出待确认项。配乐按场景推进，动作音用原文锚点，限制在提供的素材清单内。输出 UTF-8 TXT 与同名 .cast.json，再运行校验。

## 启动桌面版

安装带 Tcl/Tk 的 Python 3.11 x64。将仓库放在可写目录，在 PowerShell 运行以下命令。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Start.cmd
```

基础安装可打开界面、浏览声音库、编排和检查文稿。**首次出声需要自行配置推理后端与权重。** 公开仓库不含模型、参考人声、BGM、音效、原始 Eagle 数据库、用户存档或预编译运行库。761 个槽位是分类和调度规则，101 个音色编号是可绑定的位置。初次打开时没有录音属于正常现象。

| 想做什么 | 入口 |
| --- | --- |
| 安装本地打标、Qwen TTS、Drama 3，绑定自己的声音 | [模型与运行库](docs/models.md) |
| 批量补充声音、试听、换素材、导出 MP3 和 REAPER | [工作室手册](docs/studio.md) |
| 了解语气、拟音、音效锚点、空间与配乐 | [Skill](drama3-novel/SKILL.md) · [槽位表](drama3-novel/references/slots.md) |
| 查看测试条件及复现方式 | [性能与限制](docs/performance.md) |
| 修改软件或提交新规则 | [贡献指南](CONTRIBUTING.md) |

## 代码入口

- `Turbo-V3/studio_reader.py` 负责桌面交互和推理队列，`turbo_cache.py` 管理本地人声复用。
- `novel_ai.py`、`auto_director.py`、`voice_guard.py` 处理本地分角、场景与性别复核。
- `cue_sheet.py`、`spatial.py`、`desk_reaper.py` 处理声音标签、空间混音和工程导出。
- `drama3-novel/` 提供可单独阅读的 Skill、示例和脚本。完整命令行混音依赖同仓库的桌面模块。

原创代码使用 MIT。模型、第三方组件与用户自行导入的声音各自适用其授权条件，详见 [第三方说明](NOTICE.md)。请用有权使用的参考音，发布前核查声音授权。成人类音效分类在桌面端可用，处理前请复核内容和受众。
