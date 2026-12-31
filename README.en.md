# TingJian Studio V3

**Author · 彼岸花未开** · [中文](README.md)

TingJian turns fiction into reviewable radio drama scripts. It combines an agent-readable [Skill](drama3-novel/SKILL.md), a cue validator and a Windows editor. Speakers are mapped to voice IDs in a companion JSON file. Effects can follow a word in the manuscript instead of a fixed timestamp.

![TingJian editor](docs/studio.png)

## Try the included manuscript

Python 3.11 alone is sufficient for these checks. Run from the repository root.

```sh
python -X utf8 tools/check_script.py examples/bridge.txt
python -X utf8 tools/library.py 
python -X utf8 -m unittest discover -s tests -v
```

Expect six lines, three speaker IDs and four cues. The validator checks syntax and mapping structure. Review dramatic intent and voice assignments yourself.

## Windows desktop

Install Python 3.11 x64 with Tk. Run `py -3.11 -m venv .venv`, install `requirements.txt` using the virtual environment and launch `Start.cmd`. The desktop UI and detailed directing references are in Chinese. For local speech or tagging, install the optional [models and engines](docs/models.md). List download locations with `python tools/models.py`.

This source release includes 761 slot definitions. Supply your own licensed audio, voice references and inference binaries. The editor supports scene cues, timeline adjustments, selective rerendering, MP3 and REAPER export. Review [performance notes](docs/performance.md) and [third-party notices](NOTICE.md) before deployment. Never commit manuscripts, private recordings or local caches.
