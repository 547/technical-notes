set -e
# 与 flutter-sdk-prep 的包装命令保持一致：不写宿主 HOME、不出 telemetry 文件
export FLUTTER_SUPPRESS_ANALYTICS=true
ROOT="$PWD"
AGENTFLOW_HOME="$ROOT/.agentflow-home"
mkdir -p "$AGENTFLOW_HOME"
export HOME="$AGENTFLOW_HOME"
export PUB_CACHE="$ROOT/.agentflow-pub-cache"
export ANDROID_HOME=/Users/momo/Library/Android/sdk
export ANDROID_SDK_ROOT=/Users/momo/Library/Android/sdk
echo "== 工作区: $ROOT =="

# 仓库 checkout 后工程可能在子目录。最可靠信号是 AGENTFLOW_WORK_BRANCHES 的第一个
# token（仓库目录名，如 flutter_minimal）；不要靠 find pubspec.yaml + 排除名单——
# SDK 克隆和 pub cache 里全是 pubspec.yaml，排除名单永远补不完。
PROJ=""
_REPO=$(printf '%s' "${AGENTFLOW_WORK_BRANCHES:-}" | cut -f1 | tr -d '[:space:]')
if [ -n "$_REPO" ] && [ -f "$ROOT/$_REPO/pubspec.yaml" ]; then
  PROJ="$ROOT/$_REPO"
fi
if [ -z "$PROJ" ] && [ -f "$ROOT/pubspec.yaml" ]; then
  PROJ="$ROOT"
fi
if [ -z "$PROJ" ]; then
  _PUBSPEC=$(find "$ROOT" -maxdepth 4 -name pubspec.yaml \
    -not -path "$ROOT/.[!.]*" \
    -not -path '*/build/*' \
    -print 2>/dev/null | awk -F/ '{print NF"\\t"\$0}' | sort -n | head -1 | cut -f2-)
  [ -n "$_PUBSPEC" ] && PROJ=$(dirname "$_PUBSPEC")
fi
if [ -z "$PROJ" ] || [ ! -f "$PROJ/pubspec.yaml" ]; then
  echo "FATAL: 找不到 pubspec.yaml" >&2
  printf '# 静态门禁\n\n失败：找不到 pubspec.yaml\n' > "$ROOT/gate-report.md"
  exit 1
fi
cd "$PROJ"
echo "== 工程目录: $PROJ =="

# 用 flutter-sdk-prep 准备好的可写 SDK 包装命令（沙箱内 fvm flutter 会失败）
FLUTTER="$ROOT/.agentflow-bin/flutter"
DART="$ROOT/.agentflow-bin/dart"
if [ ! -x "$FLUTTER" ]; then
  echo 'FATAL: 找不到包装命令，请确认 flutter-sdk-prep 节点已成功' >&2
  printf '# 静态门禁\n\n失败：flutter-sdk-prep 未准备好\n' > "$ROOT/gate-report.md"
  exit 1
fi

echo '== 实际 Flutter 版本 =='
"$FLUTTER" --version
# 门禁阶段逐项收集结果，不中断（setup 阶段仍保持 set -e）
set +e

# ---- analyze：集合差只拦新增（基线由 flutter-sdk-prep 在代码改动前抓取）----
echo '== dart analyze（对比运行开始基线，只拦新增）=='
CUR="$ROOT/analyze-current.txt"
(cd "$PROJ" && "$DART" analyze --format=machine) > "$CUR" 2>&1 || true
ANALYZE_OUT=$(python3 - "$ROOT/analyze-baseline.txt" "$CUR" "$PROJ" <<'PYEOF'
import sys

def load(p, root):
    items = {}
    try:
        fh = open(p, encoding='utf-8', errors='replace')
    except OSError:
        return items
    for line in fh:
        parts = line.rstrip('\n').split('|', 7)
        if len(parts) < 8 or not parts[0].isupper():
            continue
        _sev, _t, code, path, _l, _c, _len, msg = parts
        rel = path.replace(root + '/', '') if path.startswith(root) else path
        key = (rel, code, msg)
        items[key] = items.get(key, 0) + 1
    return items

base = load(sys.argv[1], sys.argv[3])
cur = load(sys.argv[2], sys.argv[3])
new = {k: v for k, v in cur.items() if k not in base}
fixed = {k for k in base if k not in cur}
print(f"COUNT BASE={len(base)} CUR={len(cur)} NEW={len(new)} FIXED={len(fixed)}")
if not base:
    print("警告：基线为空（flutter-sdk-prep 未生成基线），当前全部计为新增")
if new:
    print("新增问题（基线外）：")
    for (rel, code, msg), cnt in sorted(new.items())[:50]:
        print(f"  {rel} [{code}] {msg}" + (f" (x{cnt})" if cnt > 1 else ""))
    if len(new) > 50:
        print(f"  ...仅列出前 50 类，共 {len(new)} 类")
sys.exit(1 if new else 0)
PYEOF
)
ANALYZE_EXIT=$?
echo "$ANALYZE_OUT"
if [ "$ANALYZE_EXIT" -eq 0 ]; then
  ANALYZE_RESULT="通过"
else
  ANALYZE_RESULT="失败：出现基线外新增问题"
  FAIL=1
fi
BASE_N=$(printf '%s' "$ANALYZE_OUT" | sed -n 's/.*BASE=\([0-9]*\).*/\1/p' | head -1)
CUR_N=$(printf '%s' "$ANALYZE_OUT" | sed -n 's/.*CUR=\([0-9]*\).*/\1/p' | head -1)
NEW_N=$(printf '%s' "$ANALYZE_OUT" | sed -n 's/.*NEW=\([0-9]*\).*/\1/p' | head -1)

# ---- format：只查本任务相对基准提交变更（含新增）的 dart 文件 ----
echo '== dart format（仅本任务变更文件）=='
BASE_COMMIT=$(cat "$ROOT/gate-base-commit.txt" 2>/dev/null) || BASE_COMMIT=""
[ -z "$BASE_COMMIT" ] && BASE_COMMIT=$(git -C "$PROJ" rev-parse HEAD)
CHANGED=$( (git -C "$PROJ" diff --name-only "$BASE_COMMIT" -- '*.dart'; git -C "$PROJ" ls-files --others --exclude-standard -- '*.dart') | sort -u )
CHANGED_COUNT=$(printf '%s' "$CHANGED" | grep -c .) || true
FORMAT_RESULT="通过（无变更 dart 文件，跳过）"
if [ "${CHANGED_COUNT:-0}" -gt 0 ]; then
  if (cd "$PROJ" && printf '%s\n' "$CHANGED" | xargs "$DART" format --output=none --set-exit-if-changed); then
    FORMAT_RESULT="通过（${CHANGED_COUNT} 个变更文件均已格式化）"
  else
    FORMAT_RESULT="失败：以下变更文件未通过格式检查（见上方日志）"
    FAIL=1
  fi
fi

# ---- test：对比运行开始基线，只拦新增失败（基线由 flutter-sdk-prep 在代码改动前抓取）----
echo '== flutter test（对比运行开始基线，只拦新增失败）=='
TEST_BASE="$ROOT/test-baseline.txt"
TEST_RAW="$ROOT/test-current-raw.json"
TEST_NEW_FILE="$ROOT/test-new.txt"
TEST_EXIST_FILE="$ROOT/test-existing.txt"
if [ ! -f "$TEST_BASE" ]; then
  echo '警告：无测试基线（flutter-sdk-prep 未生成），退回全量一票否决'
  if (cd "$PROJ" && "$FLUTTER" test --coverage); then
    TEST_RESULT="通过"
  else
    TEST_RESULT="失败（无基线，全量判定）"
    FAIL=1
  fi
else
  (cd "$PROJ" && "$FLUTTER" test --coverage --machine) > "$TEST_RAW" 2>/dev/null || true
  TEST_OUT=$(python3 - "$TEST_BASE" "$TEST_RAW" "$TEST_NEW_FILE" "$TEST_EXIST_FILE" <<'PYEOF'
import sys, json, os, re
names = {}
suites = {}
cur = set()
detail = {}
for line in open(sys.argv[2], encoding='utf-8', errors='replace'):
    s = line.strip()
    if not s.startswith('{'):
        continue
    try:
        ev = json.loads(s)
    except ValueError:
        continue
    t = ev.get('type')
    if t == 'suite':
        suites[ev['suite']['id']] = ev['suite'].get('path', '')
    elif t == 'testStart':
        names[ev['test']['id']] = (ev['test'].get('suiteID'), ev['test'].get('name', ''))
    elif t == 'testDone' and ev.get('result') in ('failure', 'error') and not ev.get('hidden'):
        sid, nm = names.get(ev.get('testID'), (None, 'test#%s' % ev.get('testID')))
        cur.add('%s: %s' % (suites.get(sid, '?'), nm))
    elif t == 'error':
        loc = ''
        for ln in (ev.get('stackTrace') or '').splitlines():
            m = re.search(r'(\S+\.dart)\s+(\d+:\d+)', ln)
            if not m:
                continue
            cand = '%s %s' % (m.group(1).split('/')[-1], m.group(2))
            if not loc:
                loc = cand
            if not m.group(1).startswith('package:'):
                loc = cand
                break
        sid_nm = names.get(ev.get('testID'))
        if loc and sid_nm:
            sid, nm = sid_nm
            detail['%s: %s' % (suites.get(sid, '?'), nm)] = loc
base = set(x.strip() for x in open(sys.argv[1], encoding='utf-8', errors='replace') if x.strip())
new = sorted(cur - base)
exist = sorted(cur & base)
with open(sys.argv[3], 'w', encoding='utf-8') as fh:
    for t in new:
        fh.write('- ' + t + '\n')
        if t in detail:
            fh.write('  断言位置: ' + detail[t] + '\n')
open(sys.argv[4], 'w', encoding='utf-8').write('\n'.join(exist) + ('\n' if exist else ''))
print('COUNT BASE=%d CUR=%d NEW=%d' % (len(base), len(cur), len(new)))
if exist:
    print('存量失败（不拦截，共 %d 个）:' % len(exist))
    for t in exist[:20]:
        print('  ' + t)
    if len(exist) > 20:
        print('  ...仅列出前 20 个')
if new:
    print('新增失败（拦截）:')
    for t in new[:50]:
        print('  - ' + t)
        if t in detail:
            print('      断言位置: ' + detail[t])
sys.exit(1 if new else 0)
PYEOF
)
  TEST_CHECK=$?
  echo "$TEST_OUT"
  TEST_BASE_N=$(printf '%s' "$TEST_OUT" | sed -n 's/COUNT BASE=\([0-9]*\).*/\1/p' | head -1)
  TEST_CUR_N=$(printf '%s' "$TEST_OUT" | sed -n 's/COUNT.*CUR=\([0-9]*\).*/\1/p' | head -1)
  TEST_NEW_N=$(printf '%s' "$TEST_OUT" | sed -n 's/.*NEW=\([0-9]*\)$/\1/p' | head -1)
  if [ "$TEST_CHECK" -eq 0 ]; then
    TEST_RESULT="通过（基线 ${TEST_BASE_N:-0} 个存量失败，无新增）"
  else
    TEST_RESULT="失败：新增失败 ${TEST_NEW_N:-?} 个（存量 ${TEST_BASE_N:-0} 个不拦截）"
    FAIL=1
  fi
fi

# ---- 报告与摘要 ----
cd "$ROOT"
{
  printf '# 静态门禁\n\n工程: %s\n\n' "$PROJ"
  printf '| 检查 | 结果 |\n|---|---|\n'
  printf '| analyze（基线 %s 类 → 当前 %s 类） | %s |\n' "${BASE_N:-?}" "${CUR_N:-?}" "$ANALYZE_RESULT"
  printf '| format（基准提交 %s） | %s |\n' "${BASE_COMMIT:0:9}" "$FORMAT_RESULT"
  printf '| flutter test | %s |\n' "$TEST_RESULT"
} > gate-report.md
if [ "$ANALYZE_EXIT" -ne 0 ]; then
  printf '\n## 新增问题\n\n%s\n' "$ANALYZE_OUT" >> gate-report.md
fi
if [ -s "$ROOT/test-new.txt" ]; then
  printf '\n## 新增失败用例（修复目标）\n\n%s\n' "$(cat "$ROOT/test-new.txt")" >> gate-report.md
fi
if [ -s "$ROOT/test-existing.txt" ]; then
  printf '\n## 存量失败用例（不拦截，仅供知悉）\n\n%s\n' "$(cat "$ROOT/test-existing.txt")" >> gate-report.md
fi
printf '\n当前全量问题清单: analyze-current.txt；analyze 基线: analyze-baseline.txt；测试新增失败: test-new.txt；测试基线: test-baseline.txt\n' >> gate-report.md

# ---- code-diff：把本任务完整 diff 作为静态产物上报（平台无需拉内网仓库）----
# gate-report.md 只给门禁结论；验收要看"到底改了哪些"，这里把基准提交到 HEAD
# 的完整 diff 写成 code-diff.md，由 runner 随工作区上传，绕开服务端拉内网仓库。
echo '== 生成 code-diff.md 产物 =='
{
  printf '# 代码改动完整 diff\n\n'
  printf '基准提交: `%s`\n' "${BASE_COMMIT:0:12}"
  printf '当前提交: `%s`\n\n' "$(git -C "$PROJ" rev-parse HEAD 2>/dev/null || echo unknown)"
  printf '```diff\n'
  git -C "$PROJ" diff --no-color "$BASE_COMMIT"..HEAD 2>&1 || printf '(git diff 执行失败，见上方错误)\n'
  printf '```\n'
} > "$ROOT/code-diff.md" 2>&1
printf 'code-diff.md 已生成: %s 字节\n' "$(wc -c < "$ROOT/code-diff.md" | tr -d ' ')"

echo '===== GATE 摘要 ====='
printf 'analyze: %s（基线 %s 类 → 当前 %s 类，新增 %s 类）\n' "$ANALYZE_RESULT" "${BASE_N:-?}" "${CUR_N:-?}" "${NEW_N:-?}"
printf 'format: %s\n' "$FORMAT_RESULT"
printf 'test: %s\n' "$TEST_RESULT"

if [ "$FAIL" -ne 0 ]; then
  echo GATE_FAILED
  exit 1
fi
echo ALL_GATES_PASSED