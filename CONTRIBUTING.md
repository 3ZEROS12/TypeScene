# 参与贡献与社区场景投稿指南（Contributing Guide）

欢迎给 TypeScene 贡献代码、词根纠错，或者把你在校园、科研、实习与日常生活里撞上的真实英文对话写成情景剧本。

---

## 一、提交前必须守住的三条底线

1. **严禁提交第三方受版权保护的内容**：不得在 PR 或 Issue 中附带商业出版词书、教材原文、真题版权文章、付费听力音频等无权再分发的材料（清单与边界见 [`docs/DATA_SOURCES.md`](./docs/DATA_SOURCES.md)）。
2. **开源协议一致**：所有随仓库合入的代码与原创文本内容，均须同意按 **[GNU GPL v3.0](./LICENSE)** 协议对外发布。
3. **脚本校验必须通过**：所有提交在合并前都需要通过与 GitHub Actions 相同的检查命令：

```bash
pnpm run check
# 等价于：
#   npx nuxt typecheck
#   node scripts/validate-custom.mjs --all-scenes
```

---

## 二、社区「场景投稿」流程（签名收录）

TypeScene 的情景实战剧本强调「真人真遭遇」——比如实验室甩锅、导师 push、租房押金扯皮、食堂窗口插队。你不需要懂复杂的 Vue 代码，用自己的 AI Agent 就能完成一次完整投稿：

1. **编写场景草稿**
   - 告诉你的 AI Agent（Claude Code / Cursor / Codex / Antigravity 等）：先阅读 [`AGENTS.md`](./AGENTS.md) 与 [`docs/agent/scenes.md`](./docs/agent/scenes.md)，根据你亲历的事件生成 1 幕 4–5 轮、含 4 档语气（`calm` / `sarcastic` / `firm` / `profane`）与多结局的 JSON 剧本。
   - 请务必在 JSON 中填写 `"author": "你的 GitHub ID 或署名"`。
2. **本地实机试玩并跑过图连通校验**
   - 先把剧本放进 `public/dicts/en/scenes/custom_scenes.json`，启动预览实操走通各条分支与结局，打磨直译和可泛化句式公式。
   - 运行校验确认无死节点、无环路、必填字段齐全：
     ```bash
     node scripts/validate-custom.mjs --only scenes
     ```
3. **两种方式投递**
   - **直接提 Issue（最轻量）**：使用「[场景投稿](../../issues/new?template=scene_submission.yml)」模板，把导出的单幕 JSON 贴进表单即可。
   - **直接提 PR**：将通过校验的场景条目追加进 `public/dicts/en/scenes/campus_scenes.json`（保留你的 `author` 字段），再补充修改 `scripts/scene_data/` 下对应构建源文件，确保 `pnpm run check` 与 `pnpm run generate` 全部通过。
4. **审校与署名收录**
   - 维护者会核对语境真实度、句式公式泛化价值与冒犯分级标注，通过后在版本更新中署名合入。

---

## 三、本地开发环境搭建（仅代码贡献）

```bash
# 环境要求：Node.js 22+、pnpm 10+
pnpm install

# 启动本地开发服务（默认 http://localhost:5567）
pnpm run dev

# 类型检查 + 数据校验
pnpm run check

# 导出纯静态站点 (.output/public)
pnpm run generate
```

如果是修正现有词根或情景，改完后请同时补充一条能复现问题的校验条件到 [`scripts/validate-custom.mjs`](./scripts/validate-custom.mjs) 中，避免同款结构错误再次混入。
