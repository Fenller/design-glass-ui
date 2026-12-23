# Design Glass UI · 浅色玻璃 UI 设计 2.0

面向 AI 编程助手的现代 UI/UX 设计 Skill，专注于液态玻璃、极简美学、响应式布局与去 AI 模板化设计。

为 Codex 等支持 SKILL.md 的助手提供界面设计、实现和评审指引。适用于网页、手机 App 和桌面应用。

先理清用户打开界面要做的事，再处理布局、动效和材质。玻璃效果主要用于悬浮导航和切换控件，正文优先保证可读性。

## 使用

将仓库放到项目的 `.agents/skills/design-glass-ui/`，确保该目录下直接包含 `SKILL.md`。重新打开项目后，在对话中输入以下示例。

> 用 $design-glass-ui 重构课表首页。让学生一眼看到下节课的时间和教室。保留现有功能，取消装饰插图，检查手机和桌面布局。

> 用 $design-glass-ui 评审这张截图，只列出最影响操作的三个问题及改法，先不要改代码。

## 目录

- [SKILL.md](SKILL.md) 设计流程和交付要求
- [references](references/) 视觉方向、布局、材质和验收方法
- [assets](assets/) 可选的玻璃控件样式、交互脚本和图标
- [agents/openai.yaml](agents/openai.yaml) 助手展示信息
- [scripts/check_ui.py](scripts/check_ui.py) 本地页面多尺寸检查

## 可选的本地检查

先启动自己的开发服务器。将下方地址替换为本地页面地址，输出目录应为新目录。

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/check_ui.py http://127.0.0.1:5173/ --out ./ui-review
```

默认检查 360×800、390×844、768×1024 和 1440×900。截图可能包含项目数据，请在分享前核对。

## 许可

[MIT + NO CLAUDE（MITNC-1.0）](LICENSE) · Copyright © 2026 Fenller

本项目采用源码可见许可，包含针对 Anthropic 及条款所定义的其他排除方的限制。使用、修改和再分发前请阅读许可全文，并保留相关声明。

[许可原版与说明](https://github.com/the-shop/mitnc)
