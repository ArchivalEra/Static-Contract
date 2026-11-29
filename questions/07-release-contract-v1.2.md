# 悬案 07：新增无分片单文件发布契约 `v1.2`

**Status:** ready-for-human

**Raised:** 2026-11-29（响应 `Octave-Full-WASM-and-WASI` 跨仓协作邀请与用户裁定）

## 背景与裁定

`v4`（`schema: 2`）与 `v1.1`（`schema: 3`）围绕自建 EdgeOne 边缘反代的 20MB 吞吐衰减约束设计，要求把单包切分为 <=5 MiB 分片、维护多编码 `variants[].chunks[]` 与 `manifest.json`，并由站点通道代理字节。

`Octave-Full-WASM-and-WASI` 新增 WASI 与 Native C-ABI 单包产线，提议推出无分片的 `v1.2` 契约。按用户裁定收口为严格无降级标准：
1. **Static-Contract 零字节托管立身之本保持不变**：本仓只维护契约、校验工具与元数据，不托管 release 字节；
2. **去除强制分片与 EdgeOne 耦合**：直接兼容标准 GitHub Release 单文件产物与 `SHA256SUMS.txt`；
3. **大陆加速下放消费端**：消费端通过镜像前缀（如 `ghproxy`）自行加速，并在本地按 `SHA256SUMS.txt` 严格验真；
4. **严格 `LICENSE` + `l1.1` `licenses.json`，禁止 `l1.0` 降级与 `right(s).json`**：`v1.2` 必须使用根目录 `LICENSE`（或显式 `localLicense`）与 `schema: "l1.1"` `licenses.json`（S26 平铺格式）；**拒收 `schema: "l1.0"`**（零静默降级），并严禁 `right.json` / `right-dist.json` / `rights.json` 出现在 release 中。

## 交付内容

- 正典规范：[specs/2026-11-29-release-contract-v1.2.md](../specs/2026-11-29-release-contract-v1.2.md)（中文存档：[specs/zh-archive/2026-11-29-release-contract-v1.2.md](../specs/zh-archive/2026-11-29-release-contract-v1.2.md)）
- 校验器：[tools/check-release-v1.2.py](../tools/check-release-v1.2.py)（不变量 R1–R6 + 严格 `l1.1` L1–L7，fail-closed，零联网，`--selftest` 全绿）
- 原有 `v4`（`schema: 2`）与 `v1.1`（`schema: 3`）保持完整向后兼容。

**Settling:** `python3 tools/check-release-v1.2.py --selftest` -- rc=0 => v1.2 严格无降级校验器自证全绿；rc!=0 => 自证未通过

## 关联

- [specs/2026-11-29-release-contract-v1.2.md](../specs/2026-11-29-release-contract-v1.2.md)
- [tools/check-release-v1.2.py](../tools/check-release-v1.2.py)
- [specs/2026-11-29-license-contract-l1.1.md](../specs/2026-11-29-license-contract-l1.1.md)
- [questions/08-license-contract-l1.1.md](./08-license-contract-l1.1.md)
