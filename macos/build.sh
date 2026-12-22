#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3.12}"
"$PYTHON" -c 'import sys; assert sys.platform == "darwin" and sys.version_info[:2] == (3,12)'
out="${BUILD_ROOT:-$PWD/build/macos}"
mkdir -p "$out"
export PYINSTALLER_CONFIG_DIR="$out/cache"
export CLANG_MODULE_CACHE_PATH="$out/module-cache"
export MACOSX_DEPLOYMENT_TARGET=14.0
export PYTHONDONTWRITEBYTECODE=1
"$PYTHON" -m PyInstaller --noconfirm --windowed --onedir --name KingServer \
  --osx-bundle-identifier com.yenningc.literatureking --distpath "$out/dist" \
  --workpath "$out/work" --specpath "$out" --paths "$PWD/Sources" \
  --add-data "$PWD/Sources/king.ico:." --add-data "$PWD/Sources/ui.html:." \
  --add-data "$PWD/Sources/schema.json:." --add-data "$PWD/Sources/pdfjs:pdfjs" \
  --add-data "$PWD/NOTICE.txt:." --add-data "$PWD/LICENSE:." --add-data "$PWD/Sources/Licenses:Licenses" \
  --add-data "$PWD/PRIVACY.md:." --add-data "$PWD/docs/macos.md:." \
  --copy-metadata mcp --copy-metadata pydantic \
  --copy-metadata jsonschema-specifications --collect-data jsonschema_specifications \
  --hidden-import king_state --hidden-import zstandard --hidden-import mcp.server.stdio \
  --exclude-module tkinter --exclude-module pytest Sources/mac_server.py
app="$out/dist/KingServer.app"
if [[ ${LK_TEST:-0} == 1 ]]; then
  cp Example/article.pdf "$app/Contents/Resources/sample.pdf"
fi
bin="$app/Contents/MacOS"
plist="$app/Contents/Info.plist"
sdk="${SDKROOT:-$(xcode-select -p)/SDKs/MacOSX.sdk}"
if [[ ! -d "$sdk" ]]; then sdk="$(xcrun --sdk macosx --show-sdk-path)"; fi
for name in LiteratureKing Vision; do
  flags=()
  if [[ $name == LiteratureKing ]]; then
    flags=(-parse-as-library)
    if [[ ${LK_TEST:-0} == 1 ]]; then flags+=(-D LK_TEST); fi
  fi
  xcrun swiftc -target "$(uname -m)-apple-macosx$MACOSX_DEPLOYMENT_TARGET" -module-name "LK$name" -sdk "$sdk" ${flags[@]+"${flags[@]}"} -swift-version 5 -O -module-cache-path "$out/module-cache" "macos/$name.swift" -o "$bin/$name"
done
mv "$bin/Vision" "$bin/LKVision"
sips -s format icns Sources/king.ico --out "$app/Contents/Resources/LiteratureKing.icns" >/dev/null
"$PYTHON" - "$plist" <<'PY'
import plistlib, sys
from pathlib import Path
sys.path.insert(0,'Sources')
from version_backup import VERSION
path=Path(sys.argv[1])
info=plistlib.loads(path.read_bytes())
info.update(CFBundleExecutable="LiteratureKing", CFBundleName="LiteratureKing",
            CFBundleDisplayName="LiteratureKing", CFBundleIconFile="LiteratureKing.icns",
            CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION,
            LSMinimumSystemVersion="14.0", NSHighResolutionCapable=True,
            NSAppTransportSecurity={"NSAllowsLocalNetworking":True})
path.write_bytes(plistlib.dumps(info))
PY
codesign --force --deep --sign - --timestamp=none "$app"
codesign --verify --deep --strict "$app"
if [[ ${LK_TEST:-0} == 1 ]]; then
  # A test build must never replace the distributable app or use a real library.
  temp=$(mktemp -d "$out/smoke.XXXXXXXX")
  LITERATUREKING_HOME="$temp" "$bin/LiteratureKing"
  exit
fi
stage=$(mktemp -d "$out/stage.XXXXXXXX")
ditto "$app" "$stage/LiteratureKing.app"
codesign --verify --deep --strict "$stage/LiteratureKing.app"
if [[ -e "$out/LiteratureKing.app" ]]; then
  mv "$out/LiteratureKing.app" "$out/LiteratureKing.app.previous-$(date +%s)"
fi
mv "$stage/LiteratureKing.app" "$out/LiteratureKing.app"
rmdir "$stage"
ditto -c -k --keepParent "$out/LiteratureKing.app" "$out/LiteratureKing-$(uname -m).zip"
