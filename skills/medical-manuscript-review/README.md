# medical-manuscript-review

**本地零上传 · 医学稿件拒稿死因严审开源 Skill**（支持 `.docx` / `.md` / `.pdf`，兼容 Claude Code / Codex / Cursor / OpenClaw）。

不堆砌动辄几千字的审稿套话，只用**「符号算术审计 + 物理隔离去相关审稿席 + 反方证伪仲裁」**挑出真正会导致初审或外审拒稿的 **3–5 条核心硬伤**，并渲染成清爽、克制的小耳（`xiaoer-artstudio-design`）日式书籍编辑风单文件 HTML 报告。

## 为什么单模型也能逼近多源审稿？

当本机装有 ≥2 个不同家族的 CLI（如 `claude` + `codex` / `gemini`）时，脚本自动分配异源互盲审稿；当本机**只有 1 个模型**时，严禁在同一上下文窗口内分饰多角（自回归锚定会导致后面的角色附和前面），而是通过三层正交机制解耦盲区：

1. **异质源 0（Python 符号算术审计）**：不依赖大模型心算，直接用本地脚本核对表文总样本量 `N` 跳变、`OR/HR` 的 `95% CI` 跨 `1.0` 却标 `P < 0.05`、点估计越出区间等确定性硬伤。
2. **物理隔离子代理 + 盲除故事包装（Seat A vs Seat B）**：
   - **Seat A（盲除叙事席）**：物理切除 `Introduction` 与 `Discussion`，只喂 `Methods + Results + Tables` 独立审方法学、混杂与过拟合（消除被作者漂亮话带偏的顺从偏倚）；
   - **Seat B（证据—主张席）**：独立上下文比对 `Results` 实测数据与 `Title / Abstract / Conclusion` 是否因果越界或选择性报告。
3. **反方证伪仲裁席（Seat C）**：独立核查原文坐标，凡拿不出精确段落/表号证据的指控或万金油套话（如作者已在 Limitations 声明过的常规局限）一律剔除。

## 安装与使用

将本目录放入对应 Agent 的 Skills 目录即可自动识别：

```bash
# Claude Code
cp -R medical-manuscript-review ~/.claude/skills/

# Codex / Cursor / OpenClaw / 通用 .agents
cp -R medical-manuscript-review ~/.agents/skills/
```

然后在本地对话中直接指定你的 `.docx`、`.md` 或 `.pdf` 手稿路径：

> 「用 `medical-manuscript-review` 严格审一下 `./draft_v1.docx`，生成 HTML 拒稿死因报告」

## 目录结构

- `SKILL.md` — Agent 执行主协议
- `prompts/` — `Seat A`（盲除叙事方法学）、`Seat B`（证据—主张越界）、`Seat C`（反方证伪极简仲裁）独立提示词
- `scripts/parse_manuscript.py` — 纯本地零网络 `.docx / .md / .pdf` 解析与符号算术审计（零第三方必装依赖）
- `scripts/detect_review_channels.py` — 多 CLI 家族嗅探与单模型物理隔离调度清单
- `scripts/render_xiaoer_report.py` — 单文件零外链极简 HTML 报告渲染器
- `examples/sample_report.html` — 黄金报告样例（可直接用浏览器打开预览）

## 开源协议

MIT License. 纯方法论分享，无任何数据收集、外链追踪或商业推广。
