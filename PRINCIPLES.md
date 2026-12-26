# PRINCIPLES · Static-Contract

> **这不是状态文档。** 这里只写「为什么这样设计」——它不随提交变化。
> 想知道**此刻**是什么样：看 [`STATE.md`](STATE.md)。

<!-- AUTO:RULES -->
> This block is rendered by `zreflect/facts.py --render-doc` from the `RULES` table in `zreflect/doc.py` (plus optional `reflect-local/principles.json`); **do not hand-edit**.
> Display-only summary; `check_facts_replay` executes structured `Rule.steps` directly at every commit.

| id | principle | judging command |
|---|---|---|
| `catalogue_derived_not_handwritten` | catalogue 严格派生不得手写：兜底 site/catalogue.json 的 releases 恒为空数组，sources.json 非空且同步器自证全绿 | `python3 reflect-local/check_catalogue.py` |
| `channel_verifier_selftest` | 通道线上验收器（scripts/verify-channels.py，含构建指纹与 owned 分流）自证全绿 | `python3 scripts/verify-channels.py --selftest` |
| `declared_not_globbed` | predicates are declarations, not filenames: the execution surface reads registry --run <phase> | `python3 zreflect/registry.py --gates` |
| `exec_position_is_a_command` | every execution position (Settling / evidence) must hold a runnable command | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;bad=doc.all_exec_position_problems();[print(p) for p in bad] or print('prose_positions=0');sys.exit(1 if bad else 0)"` |
| `falsifiable` | claims must be falsifiable: every declared gate carries a runnable --selftest | `python3 zreflect/registry.py --all-runnable` |
| `gate_and_module_disjoint` | each core file declares at most one of `GATE` or `MODULE`, never both | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;bad=doc.boundary_problems('gate_and_module_disjoint');[print(x) for x in bad] or print('gate_and_module_disjoint=ok');sys.exit(1 if bad else 0)"` |
| `hard_needs_criterion` | a rule is hard only if it has a machine criterion; without one it does not enter the table at all | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;p=doc._cmd_shape_problems();print('shape_problems=%d' % len(p));sys.exit(1 if p else 0)"` |
| `hook_not_a_gate` | `reflect-local/hook.py` is a hook adapter, never declaring `GATE = meta(...)` | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;bad=doc.boundary_problems('hook_not_a_gate');[print(x) for x in bad] or print('hook_not_a_gate=ok');sys.exit(1 if bad else 0)"` |
| `hook_shell_selftest` | 会话钩子薄壳（.kimi-code/hooks/einfacht-next.sh）语法与四例自证全绿 | `sh .kimi-code/hooks/selftest.sh` |
| `host_agnostic` | the suite's source recognizes no host's directory names or config formats | `python3 -c "import os,sys;w=['.'+chr(122)+chr(99)+chr(111)+chr(100)+chr(101)+'/','ZCODE_'+'PROJECT_DIR','hook'+'SpecificOutput'];bad=[(d,f) for d in ('zreflect','reflect-local') for r,_,fs in os.walk(d) for f in fs if f.endswith('.py') and any(k in open(os.path.join(r,f),encoding='utf-8',errors='replace').read() for k in w)];print('host_coupled=%d' % len(bad));sys.exit(1 if bad else 0)"` |
| `module_boundaries` | declarative import boundary matrix: pure `knobs.py`/`gate.py` (no `ast`), no non-`check_*` (incl. `doctor.py`) importing `check_*`, and one-way `_LAYER_RANK` DAG | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;bad=doc.boundary_problems('module_boundaries');[print(x) for x in bad] or print('module_boundaries=ok');sys.exit(1 if bad else 0)"` |
| `only_measured` | numbers/behavior trust measurement only; every fact must carry a re-run command | `python3 -c "import json,sys;sys.path.insert(0,'zreflect');import knobs;d=json.load(open(knobs.repo_path('REFLECT_FACTS'),encoding='utf-8'))['facts'];bad=[k for k,v in d.items() if not (isinstance(v,dict) and ((isinstance(v.get('steps'),list) and bool(v['steps'])) or str(v.get('cmd','')).strip()))];print('facts_without_cmd=%d' % len(bad));sys.exit(1 if bad else 0)"` |
| `owned_channels_declared` | 两条自有镜像通道（EdgeOne 与 Cloudflare）必须在 site/channels.json 中保持 owned: true 声明 | `python3 -c "import json,sys;cs=json.load(open('site/channels.json',encoding='utf-8'))['channels'];bases={c.get('base'):c.get('owned') for c in cs};want={'https://static.isui.ren/':True,'https://static.mango-mesa.ccwu.cc/':True};ok=all(bases.get(k) is v for k,v in want.items());print('ok' if ok else 'missing owned channel');sys.exit(0 if ok else 1)"` |
| `release_tools_selftest` | 正典工具链（check-license-l2.py 含 L1-L8、check-release-v2.py 含 R1-R4 与 check-ort.py ORT 适配器）自证全绿 | `python3 tools/check-license-l2.py --selftest && python3 tools/check-release-v2.py --selftest && python3 tools/check-ort.py --selftest` |
| `selfcert_harness` | every declared module must have a --selftest entry | `python3 -c "import sys;sys.path.insert(0,'zreflect');import registry;u=registry.selftest_modules()[1];print('missing_selftest=%d' % len(u));sys.exit(1 if u else 0)"` |
| `site_english_and_surface` | 站点全英文与 7 文件发布面白名单：HTML/公开目录/已发布 Markdown 零 CJK，产物恰好等于白名单 | `python3 reflect-local/check_site_lang.py` |
| `zero_byte_hosting_and_site_build` | 零字节托管与确定性站点构建：build-site.py 自证全绿（catalogue 校验双向 + 拒绝 release 件形状 + 确定性） | `python3 reflect-local/check_site_build.py` |

17 principles -- each with a judging command that **really runs**.
<!-- /AUTO:RULES -->
