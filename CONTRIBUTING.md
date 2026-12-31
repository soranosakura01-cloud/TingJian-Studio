# 参与听笺开发

欢迎提交问题、测试和补丁。请标明 Windows、Python、引擎、操作步骤、预期及实际表现。用两三句自己编写的例子复现，勿上传别人的小说、凭证、参考声或存档。若涉及变更听感，说明发声者、声源材质、空间和期望落点。

修改标签时同步 Turbo-V3/slots.txt、drama3-novel/scripts/slots.txt、对应参考文档与测试。保留旧编号和已发布标签的兼容性。不要在项目中加入自动上传正文、录音或本地目录的逻辑。

提交前运行 `python -X utf8 -m unittest discover -s tests -v` 和 `python -X utf8 tools/check_script.py examples/bridge.txt`。Windows 界面更改还请手动复核缩放、恢复上次进度和无模型启动。
