set -e
# 版本标记：run 日志第一行就能看到脚本是新版还是旧缓存，避免再混淆"改了脚本但没生效"
echo "SDK-PREP SCRIPT v5 (2026-12-11: CoW SDK+pub-cache, 6c py heredoc 顶格)"
# 避免 Flutter analytics 在沙箱里写 ~/.dart-tool（home 已重定向到 workspace，这里再显式关掉）
export FLUTTER_SUPPRESS_ANALYTICS=true
export PUB_HOSTED_URL=https://pub.flutter-io.cn
export FLUTTER_STORAGE_BASE_URL=https://storage.flutter-io.cn
# github 等外网依赖走本机代理直连必挂（GFW 断 HTTP/2）；内网/国内镜像直连
export HTTPS_PROXY=http://127.0.0.1:7890
export HTTP_PROXY=http://127.0.0.1:7890
export NO_PROXY="localhost,127.0.0.1,.gree.com,loopforge.wlab.de5.net,pub.flutter-io.cn,storage.flutter-io.cn"
export no_proxy="$NO_PROXY"
# pub 内部再调 git，不读 ~/.gitconfig；强制 HTTP/1.1 防 HTTP2 framing layer 错误
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=http.version
export GIT_CONFIG_VALUE_0=HTTP/1.1
ROOT="$PWD"
AGENTFLOW_HOME="$ROOT/.agentflow-home"
mkdir -p "$AGENTFLOW_HOME"
export HOME="$AGENTFLOW_HOME"
export PUB_CACHE="$ROOT/.agentflow-pub-cache"
export ANDROID_HOME=/Users/momo/Library/Android/sdk
export ANDROID_SDK_ROOT=/Users/momo/Library/Android/sdk
echo "== 工作区: $ROOT =="

# 1) 定位工程根目录
# 最可靠信号：AGENTFLOW_WORK_BRANCHES 第一个 token 是仓库目录名（如 flutter_minimal）。
# 不要再靠 find pubspec.yaml + 列排除名单——SDK 克隆、pub cache 里全是 pubspec.yaml，
# 排除名单永远补不完（这次 gate 就被 .agentflow-pub-cache 里的包 pubspec 坑了）。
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
  exit 1
fi
echo "工程目录: $PROJ"

# 2) 解析工程所用 Flutter 版本：.fvm/fvm_config.json -> .fvm/flutter_sdk 软链 -> global default
VER=""
if [ -f "$PROJ/.fvm/fvm_config.json" ]; then
  VER=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('flutterSdkVersion',''))" "$PROJ/.fvm/fvm_config.json" 2>/dev/null || true)
fi
if [ -z "$VER" ] && [ -L "$PROJ/.fvm/flutter_sdk" ]; then
  VER=$(basename "$(readlink "$PROJ/.fvm/flutter_sdk")")
fi
FVM_HOME="/Volumes/SanDiskExtremeSSD/DevCache/fvm"
if [ -z "$VER" ]; then
  VER=$(basename "$(readlink "${FVM_HOME}/default")")
fi
SRC="$FVM_HOME/versions/$VER"
if [ ! -x "$SRC/bin/flutter" ]; then
  echo "FATAL: 找不到 Flutter SDK: $SRC" >&2
  exit 1
fi
echo "Flutter 版本: $VER (源: $SRC)"

# 3) SDK 用 APFS 写时复制(CoW)从 fvm 版本目录克隆到工作区（类 git worktree 共享对象库）
# 必须用真实目录而非软链：flutter 启动会 readlink 后写 bin/cache/engine.stamp、engine.realm，
# 软链指向 DevCache 会被 sandbox 拒绝写入（工作区外不可写）。
# DevCache/fvm 与 workspace 同在 /Volumes/SanDiskExtremeSSD 一个 APFS 卷，cp -ac 是真 CoW：2.1G 约 3-4s、不额外占空间、改 stamp 只分裂极小块。
# 每次 run 从当前版本克隆，fvm use / global 切版本后下次 run 自动跟随。
SDK="$ROOT/.agentflow-flutter-sdk"
rm -rf "$SDK"
cp -ac "$SRC" "$SDK"
echo "CoW SDK: $SDK <- $SRC (fvm 版本: $VER)"

# 4) pub cache：APFS 写时复制(CoW)从 DevCache 克隆到工作区（类 git worktree）
# 必须真实目录而非软链：pub get 会删 git cache 旧条目再重拉、写新包，软链指向 DevCache 会被 sandbox 拒写（exit 66）。
# DevCache/pub-cache 与 workspace 同卷，cp -ac 是真 CoW：4.4G 约 35s、不额外占空间、pub 写只分裂极小块。
SHARED_PUB="/Volumes/SanDiskExtremeSSD/DevCache/pub-cache"
if [ ! -d "$SHARED_PUB/hosted" ]; then
  echo "FATAL: DevCache pub-cache 不存在: $SHARED_PUB" >&2
  exit 1
fi
PUB_CACHE="$ROOT/.agentflow-pub-cache"
rm -rf "$PUB_CACHE"
cp -ac "$SHARED_PUB" "$PUB_CACHE"
echo "CoW pub cache: $PUB_CACHE <- $SHARED_PUB"

# 4a) pubspec.lock 被 .gitignore 排除，clone 出来的 workspace 没有锁文件；
# 从本机仓库拷入，避免 pub get 在线重新解依赖而超时。
SRC_LOCK="/Users/momo/Documents/work/codes/projects/flutter-pin-module/pubspec.lock"
if [ ! -f "$PROJ/pubspec.lock" ] && [ -f "$SRC_LOCK" ]; then
  # 只有 pin 仓库才借用本机锁文件，其他项目不拷（避免把 pin 的依赖写进别人的工程）
  case "$_REPO" in
    *pin*)
      cp "$SRC_LOCK" "$PROJ/pubspec.lock"
      echo "已补入 pubspec.lock: $PROJ/pubspec.lock"
      ;;
    *)
      echo "跳过补锁：$_REPO 非 pin 仓库，依赖锁需工程自带"
      ;;
  esac
fi

# 5) 生成包装命令（绝对路径调用克隆的 SDK；把 home/cache/android 路径固定在 workspace）
mkdir -p "$ROOT/.agentflow-bin"
printf '#!/bin/sh\nexport FLUTTER_SUPPRESS_ANALYTICS=true\nexport PUB_HOSTED_URL=https://pub.flutter-io.cn\nexport FLUTTER_STORAGE_BASE_URL=https://storage.flutter-io.cn\nexport HTTPS_PROXY=http://127.0.0.1:7890\nexport HTTP_PROXY=http://127.0.0.1:7890\nexport NO_PROXY="localhost,127.0.0.1,.gree.com,pub.flutter-io.cn,storage.flutter-io.cn"\nexport GIT_CONFIG_COUNT=1\nexport GIT_CONFIG_KEY_0=http.version\nexport GIT_CONFIG_VALUE_0=HTTP/1.1\nexport HOME="%s/.agentflow-home"\nmkdir -p "$HOME"\nexport PUB_CACHE="%s"\nexport ANDROID_HOME=/Users/momo/Library/Android/sdk\nexport ANDROID_SDK_ROOT=/Users/momo/Library/Android/sdk\nexec "%s/bin/flutter" "$@"\n' "$ROOT" "$PUB_CACHE" "$SDK" > "$ROOT/.agentflow-bin/flutter"
printf '#!/bin/sh\nexport PUB_HOSTED_URL=https://pub.flutter-io.cn\nexport FLUTTER_STORAGE_BASE_URL=https://storage.flutter-io.cn\nexport HTTPS_PROXY=http://127.0.0.1:7890\nexport HTTP_PROXY=http://127.0.0.1:7890\nexport NO_PROXY="localhost,127.0.0.1,.gree.com,pub.flutter-io.cn,storage.flutter-io.cn"\nexport GIT_CONFIG_COUNT=1\nexport GIT_CONFIG_KEY_0=http.version\nexport GIT_CONFIG_VALUE_0=HTTP/1.1\nexport HOME="%s/.agentflow-home"\nmkdir -p "$HOME"\nexport PUB_CACHE="%s"\nexport ANDROID_HOME=/Users/momo/Library/Android/sdk\nexport ANDROID_SDK_ROOT=/Users/momo/Library/Android/sdk\nexec "%s/bin/cache/dart-sdk/bin/dart" "$@"\n' "$ROOT" "$PUB_CACHE" "$SDK" > "$ROOT/.agentflow-bin/dart"
chmod +x "$ROOT/.agentflow-bin/flutter" "$ROOT/.agentflow-bin/dart"
echo "包装命令: $ROOT/.agentflow-bin/{flutter,dart}"

# 6a) 用离线缓存生成 .dart_tool/package_config.json；后续 analyze/test 直接复用。
(cd "$PROJ" && "$ROOT/.agentflow-bin/flutter" pub get --offline)

# 6b) 静态门禁基线：运行开始（代码未改动前）的全量问题清单。
# gate 节点只对"新增"做集合差拦截，存量债不追溯；还债后基线自动变好，无需维护。
BASE="$ROOT/analyze-baseline.txt"
(cd "$PROJ" && "$ROOT/.agentflow-bin/dart" analyze --format=machine) > "$BASE" || true
git -C "$PROJ" rev-parse HEAD > "$ROOT/gate-base-commit.txt"
BASE_COUNT=$(grep -c '^[A-Z]*|' "$BASE" 2>/dev/null) || true
echo "门禁基线: ${BASE_COUNT:-0} 类问题 ($BASE); format 基准提交: $(cat "$ROOT/gate-base-commit.txt")"

# 6c) 测试门禁基线：运行开始（代码未改动前）全量测试的失败用例名单。
# gate 节点对测试失败同样只拦"新增"，存量失败只记录不拦截。
TB="$ROOT/test-baseline.txt"
if (cd "$PROJ" && "$ROOT/.agentflow-bin/flutter" test --machine) > "$ROOT/test-baseline-raw.json" 2>/dev/null; then
  : > "$TB"
  echo "测试基线: 全量通过，无存量失败"
else
  python3 - "$ROOT/test-baseline-raw.json" "$TB" <<'PYEOF'
 import sys, json, os
names = {}
suites = {}
failed = set()
for line in open(sys.argv[1], encoding='utf-8', errors='replace'):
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
        failed.add('%s: %s' % (suites.get(sid, '?'), nm))
out = sorted(failed)
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(out) + ('\n' if out else ''))
print('测试基线: %d 个存量失败用例' % len(out))
PYEOF
fi

# 6) 自检：实际版本（不再用 | head 掩盖退出码）
VERSION_OUT="$ROOT/.agentflow-flutter-version.txt"
if ! "$ROOT/.agentflow-bin/flutter" --version > "$VERSION_OUT" 2>&1; then
  cat "$VERSION_OUT" >&2
  echo "FATAL: Flutter SDK 自检失败" >&2
  exit 1
fi
head -3 "$VERSION_OUT"
echo FLUTTER_SDK_READY