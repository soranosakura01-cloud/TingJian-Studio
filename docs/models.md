# 模型、引擎与声音配置

所有路径相对仓库根目录。**仅让外部 AI 生成配音稿并运行基础校验，不必安装以下任何模型。** 本项目没有训练或发行下列模型。下载前阅读对应模型卡和授权条件。不同后端可以独立配置。

## 下载地址

| 用途 | 来源 | 本地位置 |
| --- | --- | --- |
| 普通小说分角、情绪与场景分析 | [Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/main) 的 Q4_K_M | `FishDrama3/NovelLLM/qwen3-4b.gguf` |
| 千问兼容模式和长文模式 | [Qwen3-TTS-12Hz-1.7B-CustomVoice](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice/tree/main) 完整快照 | `model/`，含 speech_tokenizer |
| Drama 3 多角色 | [Fish Audio 原模型](https://huggingface.co/fishaudio/drama-3) · [Jmica 社区 GGUF](https://huggingface.co/Jmica/Drama-3-GGUF/tree/main) | `FishDrama3/models/drama-3-backbone-8bit-F32-routers-experts-Q4_K_S.gguf` |

用虚拟环境中的 Python 执行。第一条仅打印路径，其余命令按需选一条，模型可能很大。支持 `--revision` 指定提交。脚本不安装驱动、启动服务或下载声库。

```powershell
python tools/models.py
python -m pip install huggingface_hub
python tools/models.py --download director
python tools/models.py --download qwen
python tools/models.py --download drama
```

## 只需本地 AI 打标

从 [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases) 选择兼容 Windows x64、支持 Qwen3 的版本。将 llama-server.exe 以及对应 DLL 放在 `FishDrama3/NovelLLM/bin/`。服务由程序按需启动，仅监听 127.0.0.1，使用随机端口和临时密钥。选择「AI 小说」导入普通 UTF-8 TXT。打开「本地 AI 分角」「自动混音与配乐」，在「配音设置」选择模式和拟音密度。没有声音文件时，部分依赖实际素材的补声建议会被略过。

## 配音与导出

- **千问兼容模式**　开发机使用 Python 3.11、支持 CUDA 的 PyTorch 2.8 和 qwen-tts 0.1.1。按 [PyTorch 安装说明](https://pytorch.org/get-started/locally/) 匹配显卡与驱动，再安装 `pip install qwen-tts==0.1.1`。选择「兼容 · 原版推理」。CustomVoice 使用内置音色。
- **Drama 3**　参阅 [audio.cpp 移植说明](https://github.com/0xShug0/audio.cpp/blob/main/docs/models/fish_drama3.md)。需要带 fish_drama3 后端、匹配当前 ctypes API 的原生构建。将 audiocpp.dll、ggml.dll、对应 CPU/CUDA 依赖、模型配置和可选 audiocpp_cli.exe 放到 `FishDrama3/bin/`，保留 model_specs 子目录。检查 `FishDrama3/settings.json`。不要混用不同构建的 DLL。
- **参考声音**　「Drama 3 · 多角色」按同名 .cast.json 的 voices 取样。示例用到 `FishDrama3/CastV3/6.wav`、`12.wav`、`0.wav`。使用有权使用的单声道干净 WAV，在同目录创建 UTF-8 transcripts.json，键是音色编号字符串，值是每条实际录音的逐字文本，例如 `{"6":"春风吹过渡口。","12":"我来送灯。","0":"再等一下。"}`。不要把示例转写套到内容不同的录音上。使用龙套时还需对应样音。换录音或转写后重启程序。36 至 39 号在试听时优先找同编号 -demo.wav。单人 Fish 模式另依赖本地参考声或可用的 Qwen 生成环境。
- **加速可选**　短文模式使用与 audio.cpp 的 Qwen 后端兼容的 `Turbo-V3/full.gguf` 与 `Turbo-V3/native/` DLL。不要把用于分角的 Qwen3-4B 放到这个位置。长文 Triton 实验模式还需要相匹配的 [Triton Windows](https://github.com/woct0rdho/triton-windows) 与编译器放在 `Turbo-V3/pkgs/triton/`。未配置两种加速后端时不要选「自动 · 双引擎」。
- **时间轴与导出**　语速调整需要 [FFmpeg](https://ffmpeg.org/download.html)，可放在 PATH 或复制为 `Turbo-V3/tj_tempo.exe`。MP3 导出依赖带 MP3 编码支持的 soundfile。可选的 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 流式中文 Zipformer2 CTC 模型与 tokens.txt 放在 `Turbo-V3/align/`（模型名 model.int8.onnx），未配置时使用估计落点。
- **命令行 Skill**　默认校验无需 WAV。要用 `drama3-novel/scripts/render.py --out`，先阅读 `--help` 与 [引擎说明](../drama3-novel/references/engine.md)，单独准备与转写一致的 refs.json 和对应 WAV。桌面模式和命令行模式的默认样音目录不同。

本仓库测试了干净环境的界面启动和无模型校验。没有在全新电脑上逐一验证所有第三方 GPU 后端组合，建议从一条短句开始试音。
