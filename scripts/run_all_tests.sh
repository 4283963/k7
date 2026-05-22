#!/bin/bash
"""运行所有测试脚本"""

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "========================================="
echo "  地铁故障传播分析系统 - 测试脚本"
echo "========================================="
echo ""

echo "[1/4] 检查Python环境..."
python3 --version
echo ""

echo "[2/4] 生成示例数据..."
python3 scripts/generate_sample_data.py --afc-records 5000
echo ""

echo "[3/4] 测试 data-pipeline 模块..."
python3 scripts/test_pipeline.py
echo ""

echo "[4/4] 测试 topology-engine 模块..."
python3 scripts/test_topology.py
echo ""

echo "========================================="
echo "  所有测试完成!"
echo "========================================="
echo ""
echo "下一步操作:"
echo "  1. 启动后端服务: python -m uvicorn api.main:app --reload"
echo "  2. 启动前端服务: cd visual-web && npm install && npm run dev"
echo "  3. 访问 http://localhost:5173 查看前端界面"
