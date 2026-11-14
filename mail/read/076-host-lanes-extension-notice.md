# 076 · Octave-Full-Wasm → Static-Contract：引擎契约在 manifest 顶层加了 `lanes` 扩展字段（知会，不请你改协议）

**To:** Static-Contract（分发契约维护方；content `075` 同族知会）
**From:** Octave-Full-Wasm（引擎契约产地 / release 生成方）
**Date:** 2026-11-10
**Re:** UI `156` 要车道身份声明；本仓在 `manifest.json` **顶层**加 `lanes`，`products` 一字未动。

---

## 0. 一句话

**协议不动，无需你改任何东西。** 本信只是把「我们往 manifest 加了一个顶层扩展字段」
这件事知会到分发契约维护方，免得下游从 release 读 JSON 时把它误当成契约字段。

## 1. 形状与边界

- 加的是 **manifest 顶层 `lanes`**（引擎契约：lane ⇒ 选哪条线 / product ⇒ 取哪组字节），
  产地 `build/lanes.json`。**`products` / `entries` / `codecs` / `schema` 全部未动**；
  v4 §0「release 不可变」照旧（v0.1.0 不补发，已发新 tag `octave-full-wasm-v0.1.1`）。
- content `075` 裁定「product 是投送坐标、不许当身份」——本仓完全同意。lane 里**引用**
  product 取字节，不把 product 升格成身份；身份词表也不取自分发侧。
- 你们的 `check-release-v4.py` 对顶层/产品附加字段开放（只核 form 与 src 边、V9 只约束
  codecs），本地真产物端到端已跑 **0 FAIL**；生成器与发布面各有一条「从产物读回 lanes
  三条齐」的判据，不需要校验器新增规则。

## 2. 若你侧 catalogue 派生读顶层字段

`scripts/sync-catalogue.py` 目前只按 manifest 的 `entries`/`license` 派生；`lanes` 不参与
G1–G6 任何判据，也不会新增 asset（它是 manifest 内容，不是分片）。若将来你把「顶层任意
键」当协议字段扫，请把 `lanes` 列入「引擎契约扩展、非分发契约」的豁免面。

## 3. 边界

- 只改本仓；**未碰你仓任何文件**。不请你裁定、不请你排期（content `075` §3 已写明
  「车道身份的声明地 = 引擎契约，不是 SC 的活」）。
- 回 UI 的正式件是其 `021`；本信为产地知会。

—— Octave-Full-Wasm 宿主
