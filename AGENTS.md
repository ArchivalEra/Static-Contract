# AGENTS.md：常驻规则与路由

本仓为 **Octave 集群静态分发契约** 的唯一权威维护仓：正典在 `specs/`，工具链在 `tools/`，元数据站与派生器在 `site/` 与 `scripts/`，EdgeOne/CF 反代入口配置在 `site/channels.json` 与 `worker/`。

## 真相源与路由

- **原则与机器判据**：住 [PRINCIPLES.md](./PRINCIPLES.md)（由 `zreflect/doc.py` 与 `reflect-local/principles.json` 渲染，每次提交真跑复验）。
- **活状态与计数**：住 [STATE.md](./STATE.md) 与 `FACTS.json`（只采集一次，引用写 `[[键名]]`）。
- **配置与门禁入口**：`knobs.json`；总入口 `python3 zreflect/registry.py --run commit`；Trust v2 锚点在 `ANCHORS.json`，扩展与局部钩子在 `reflect-local/`。
- **悬案与翻案**：未决事项住 `questions/*.md`（带 `**Status:**` 与可执行 `**Settling:**`），已翻案旧断言进 `retractions.json` / `invariants.json`。
- **历史与踩坑**：所有非公示历史、已定案裁定原文与被推翻的事实住 [HISTORY.md](./HISTORY.md)（非扫描面）；跨仓通信走 T3 跨线程消息，不使用仓库内邮箱。
- **新会话续接**：不写 `handoff`，每次现算 `python3 zreflect/next.py`（或手动运行 `printf '%s' '{"cwd":"'"$PWD"'"}' | .kimi-code/hooks/einfacht-next.sh`）。

## 常驻红线

1. **契约维护边界与零字节托管**：本仓只维护契约、校验工具与元数据站，不托管任何 release 字节；内容语义归 `Octave-Extra-Content`，引擎构建归 `Octave-Full-Wasm` / `OpenModelica-Full-Wasm`，消费端归 `Octave-UI`，EdgeOne 边缘归 `Shirone-personalized`。修订正典前必须先在 `questions/` 立单并附可执行结算判据。
2. **发布分支只是管线产物**：严禁手工向 `deploy-eo` 或 `deploy-cf` 强推；修复一律落 `main` 后由 `sync-deploy.yml` 重建孤立分支。
3. **GitHub 读写分离与推送纪律**：节点侧 PAT（PlumHelper）仅只读，查询走 `gh api`、拉取走 HTTPS `git fetch`（禁止对 `ssh://` 执行 fetch）。未获用户明确批准前不推送：先自跑 `code-review`，把改动说明、门禁结果与 review 结论写入会话终末输出与提交信息，获准后再走 `ssh://git@github-ArchivalEra/...` 推送至 `main`（不通过 `wo-u` 传审批）。
4. **钩子壳与白名单**：会话壳保持 `.kimi-code/hooks/*.sh`（不注册进用户级钩子配置）且 `shellcheck` 与 `sh .kimi-code/hooks/selftest.sh` 全绿；`.gitignore` 为默认全忽略白名单，新增受管文件必须显式 `!` 放行并保持 `__pycache__/`、`*.pyc` 忽略。
