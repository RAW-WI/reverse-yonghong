#!/usr/bin/env bash
# 资源导出单页 -> 完整资源部署包（默认）；再生成一份报告模板 live 版（可选）
# 用法：cd 报告页面/工厂已有页面导出/资源导出/工艺节拍/yonghong && bash clone.sh
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../../../.." && pwd)"
SRC="$ROOT/报告页面/工厂已有页面导出/资源导出/工艺节拍.jar"

mkdir -p "$HERE/out"
cd "$ROOT/vdbi_tool"

# 1) 资源部署包（11.0，含连接/依赖页/查询/主题）
PYTHONPATH=. python3 -m vdbi.cli clone "$SRC" \
  -o "$HERE/out/工艺节拍-部署.jar" \
  --format resource --name "工艺节拍-部署"

# 2) 可选：报告模板 live 版（单页、不带连接）
PYTHONPATH=. python3 -m vdbi.cli clone "$SRC" \
  -o "$HERE/out/工艺节拍-live.jar" \
  --format template --name "工艺节拍-live"
