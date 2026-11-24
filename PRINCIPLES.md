# PRINCIPLES · Static-Contract

> **这不是状态文档。** 这里只写「为什么这样设计」——它不随提交变化。
> 想知道**此刻**是什么样：看 [`STATE.md`](STATE.md)。

<!-- AUTO:RULES -->
> This block is rendered by `zreflect/facts.py --render-doc` from the `RULES` table in `zreflect/doc.py` (plus optional `reflect-local/principles.json`); **do not hand-edit**.
> Every row's judging command is executed verbatim at every commit (`check_facts_replay`).

| id | principle | judging command |
|---|---|---|
| `assertion_lifecycle` | a retracted claim must not quietly return as current state | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_retractions.py'))"` |
| `catalogue_derived_not_handwritten` | catalogue 严格派生不得手写：兜底 site/catalogue.json 的 releases 恒为空数组，sources.json 非空且同步器自证全绿 | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_catalogue.py'))"` |
| `channel_verifier_selftest` | 通道线上验收器（scripts/verify-channels.py，含构建指纹与 owned 分流）自证全绿 | `python3 scripts/verify-channels.py --selftest` |
| `comments_earn_their_place` | explanation volume must fit AST complexity under `mismatch`, or carry no docstrings under `strict` | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_explain.py'))"` |
| `core_sealed` | shared suite core modules, gates, hooks, and language packs match `zreflect/SEAL.json` | `python3 zreflect/registry.py --verify-seal` |
| `declared_not_globbed` | predicates are declarations, not filenames: the execution surface reads registry --run <phase> | `python3 zreflect/registry.py --gates` |
| `exec_position_is_a_command` | every execution position (stamp cmd / pin cmd / Settling / evidence) must hold a runnable command | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;bad=doc.all_exec_position_problems();[print(p) for p in bad] or print('prose_positions=0');sys.exit(1 if bad else 0)"` |
| `falsifiable` | claims must be falsifiable: every declared gate carries a runnable --selftest | `python3 zreflect/registry.py --all-runnable` |
| `hard_needs_criterion` | a rule is hard only if it has a machine criterion; without one it does not enter the table at all | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;p=doc._cmd_shape_problems();print('shape_problems=%d' % len(p));sys.exit(1 if p else 0)"` |
| `hook_shell_selftest` | 会话钩子薄壳（.kimi-code/hooks/einfacht-next.sh）语法与四例自证全绿 | `sh .kimi-code/hooks/selftest.sh` |
| `host_agnostic` | the suite's source recognizes no host's directory names or config formats | `python3 -c "import os,sys;w=['.'+chr(122)+chr(99)+chr(111)+chr(100)+chr(101)+'/','ZCODE_'+'PROJECT_DIR','hook'+'SpecificOutput'];bad=[(d,f) for d in ('zreflect','reflect-local') for r,_,fs in os.walk(d) for f in fs if f.endswith('.py') and any(k in open(os.path.join(r,f),encoding='utf-8',errors='replace').read() for k in w)];print('host_coupled=%d' % len(bad));sys.exit(1 if bad else 0)"` |
| `machine_rows` | machine rows are defined in one place (`i18n.ROWS`) for both producers and consumers | `python3 -c "import sys;sys.path.insert(0,'zreflect');import i18n;print('rows=%d' % len(i18n.ROWS));sys.exit(0 if i18n.ROWS else 1)"` |
| `no_retired_names` | retired names must not appear as current state; sha provenance and age are checkable | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_stale.py'))"` |
| `number_once` | each number is produced once and re-reconciled every commit: documents cite it as `[[key]]`, never hand-copy it | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_facts.py'))"` |
| `only_measured` | numbers/behavior trust measurement only; every fact must carry a re-run command | `python3 -c "import json,sys;sys.path.insert(0,'zreflect');import knobs;d=json.load(open(knobs.repo_path('REFLECT_FACTS'),encoding='utf-8'))['facts'];bad=[k for k,v in d.items() if not (isinstance(v,dict) and str(v.get('cmd','')).strip())];print('facts_without_cmd=%d' % len(bad));sys.exit(1 if bad else 0)"` |
| `open_questions_settle` | every unresolved open question must carry a runnable settler | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_questions.py'))"` |
| `release_tools_selftest` | 正典工具链（make-manifest-v4.py、check-release-v4.py 含 V1-V11 与 check-license-l1.py 含 L1-L5）自证全绿 | `python3 -c "import subprocess,sys;r1=subprocess.run([sys.executable,'tools/make-manifest-v4.py','--selftest']).returncode;r2=subprocess.run([sys.executable,'tools/check-release-v4.py','--selftest']).returncode;r3=subprocess.run([sys.executable,'tools/check-license-l1.py','--selftest']).returncode;sys.exit(1 if (r1 or r2 or r3) else 0)"` |
| `selfcert_harness` | every declared module must have a --selftest entry | `python3 -c "import sys;sys.path.insert(0,'zreflect');import registry;u=registry.selftest_modules()[1];print('missing_selftest=%d' % len(u));sys.exit(1 if u else 0)"` |
| `site_english_and_surface` | 站点全英文与 8 文件发布面白名单：HTML/公开目录/已发布 Markdown 零 CJK，废弃契约标 DEPRECATED，产物恰好等于白名单 | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_site_lang.py'))"` |
| `snapshot_hygiene` | a mutable global imported across modules is a value copy: read via the module attribute instead | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_snapshots.py'))"` |
| `style_is_not_a_rule` | style preferences do not enter the rule table | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;style=('style','naming','comment','layout','format');bad=[r.id for r in doc.all_rules() if r.id in style];print('style_ids=%d' % len(bad));sys.exit(1 if bad else 0)"` |
| `three_readmes` | the README group is checked structurally and kept in the same push batch | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_readme_sync.py'))"` |
| `zero_byte_hosting_and_site_build` | 零字节托管与确定性站点构建：build-site.py 自证全绿（catalogue 校验双向 + 拒绝 release 件形状 + 确定性） | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_site_build.py'))"` |
| `zero_language` | zero language in the core: user-visible messages go through M(code); machine contracts are untranslatable by construction | `python3 -c "import sys;sys.path.insert(0,'zreflect');import doc;sys.exit(doc.enforced_by('check_i18n.py'))"` |

24 principles -- each with a judging command that **really runs**.
<!-- /AUTO:RULES -->
