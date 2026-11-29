# 悬案 07：新增无分片单文件发布契约 `v1.2`

**Status:** ready-for-human

**Raised:** 2026-11-29（响应 `Octave-Full-WASM-and-WASI` 跨仓协作邀请与用户裁定）

## 背景与裁定

`v4`（`schema: 2`）与 `v1.1`（`schema: 3`）围绕自建 EdgeOne 边缘反代的 20MB 吞吐衰减约束设计，要求把单包切分为 <=5 MiB 分片、维护多编码 `variants[].chunks[]` 与 `manifest.json`，并由站点通道代理字节。

`Octave-Full-WASM-and-WASI` 新增 WASI 与 Native C-ABI 单包产线（参考 `Seekstorm-WASI-and-C-ABI-and-nshm` 的 GitHub Release 产线：`SHA256SUMS.txt` + 单包 `.tar.gz`/`.zip`/`.wasm`），提议推出无分片的 `v1.2` 契约。用户已明确裁定立项方向：
1. **Static-Contract 零字节托管立身之本保持不变**：本仓继续只维护契约、校验工具与元数据，不托管任何 release 字节；
2. **去除强制分片与自建 EdgeOne 加速假设**：直接兼容标准 GitHub Release 单文件产物与 `SHA256SUMS.txt`；
3. **大陆与全球加速下放消费端**：消费端通过镜像前缀（如 `ghproxy` 等）自行加速拉取，并在本地按 `SHA256SUMS.txt` 严格验真；
4. **复用 `l1.1` 并兼容 `l1.0` 许可协议**：通过随发行同放的 `rights.json`（推荐 `schema: "l1.1"` 含 `name`、`version`、可选 `copyright` 及 `third_party[].version/copyright`，同时向后兼容 `schema: "l1.0"`）与 `LICENSE` / `notice` 文件完成机器可验证合规，不重复发明新的许可格式。

## 交付内容

- 正典规范：[specs/2026-11-29-release-contract-v1.2.md](../specs/2026-11-29-release-contract-v1.2.md)（中文存档：[specs/zh-archive/2026-11-29-release-contract-v1.2.md](../specs/zh-archive/2026-11-29-release-contract-v1.2.md)）
- 校验器：[tools/check-release-v1.2.py](../tools/check-release-v1.2.py)（不变量 R1–R6 + 复用 `l1.1`/`l1.0` L1–L7，fail-closed，零联网，`--selftest` 全绿）
- 原有 `v4`（`schema: 2`）与 `v1.1`（`schema: 3`）保持完整向后兼容。

**Settling:** `python3 tools/check-release-v1.2.py --selftest` -- rc=0 => v1.2 无分片单文件发布契约规范（对齐 l1.1 并兼容 l1.0）与校验器自证全绿，待用户确认定稿后转为 resolved；rc!=0 => 契约校验自证未通过

## 关联

- [specs/2026-11-29-release-contract-v1.2.md](../specs/2026-11-29-release-contract-v1.2.md)
- [tools/check-release-v1.2.py](../tools/check-release-v1.2.py)
- [specs/2026-11-29-license-contract-l1.1.md](../specs/2026-11-29-license-contract-l1.1.md)
- [specs/2026-11-24-license-contract-l1.0.md](../specs/2026-11-24-license-contract-l1.0.md)
- [specs/2026-10-30-release-contract-v4.md](../specs/2026-10-30-release-contract-v4.md)
