#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
TOOL=../../../vdbi_tool
JAR='out/HE缸体区间分析示范.jar'
export PYTHONPATH="$TOOL${PYTHONPATH:+:$PYTHONPATH}"
python3 -m vdbi.cli build spec.json -o "$JAR" "$@"
python3 -m vdbi.cli verify "$JAR"
ROOT="${VDBI_ROOT:-/Applications/vividimeBI}"
JDK="${JAVA_HOME:-$ROOT/jdk/Contents/Home}"
if [[ -f "$ROOT/vividime/product/product.jar" && -x "$JDK/bin/javac" ]]; then
  bash "$TOOL/scripts/java_check.sh" "$JAR"
else
  echo "未运行 Java 产品解析校验（缺少产品类库或 JDK）" >&2
fi
