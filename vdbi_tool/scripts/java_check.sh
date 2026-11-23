#!/bin/sh
# 用永洪服务端自带的 product.jar 校验生成的页面/metaInfo 是否能被真实产品解析。
# 需要已安装 /Applications/vividimeBI（含 jdk 与 product 目录）。
set -e
ROOT="${VDBI_ROOT:-/Applications/vividimeBI}"
JAVA_HOME="${JAVA_HOME:-$ROOT/jdk/Contents/Home}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CP="$ROOT/vividime/product/product.jar:$ROOT/vividime/product/base.jar:$ROOT/vividime/product/thirds.jar"
OUT="${TMPDIR:-/tmp}/vdbi-javacheck"
mkdir -p "$OUT"
"$JAVA_HOME/bin/javac" -nowarn -cp "$CP" -d "$OUT" "$HERE/java/VdbiCheck.java"
exec "$JAVA_HOME/bin/java" -cp "$OUT:$CP" VdbiCheck "$@"
