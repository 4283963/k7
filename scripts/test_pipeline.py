#!/usr/bin/env python3
"""测试 data-pipeline 模块"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from data_pipeline import AFCPipeline
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_pipeline():
    """测试数据处理管线"""
    data_dir = Path(__file__).parent.parent / "data"
    afc_file = data_dir / "afc_sample.csv"

    if not afc_file.exists():
        logger.error(f"AFC数据文件不存在: {afc_file}")
        logger.info("请先运行 generate_sample_data.py 生成示例数据")
        return False

    logger.info("=== 测试 data-pipeline 模块 ===")

    pipeline = AFCPipeline()

    logger.info("\n1. 运行数据处理管线...")
    result = pipeline.run(str(afc_file), is_peak=True)

    logger.info(f"\n2. 数据摘要:")
    logger.info(f"  清洗后记录数: {len(result.cleaned_data)}")
    logger.info(f"  流量记录数: {len(result.flow_data)}")
    logger.info(f"  拥堵记录数: {len(result.congestion_data)}")

    logger.info(f"\n3. 拥堵情况汇总:")
    for key, value in result.summary.items():
        logger.info(f"  {key}: {value}")

    logger.info(f"\n4. 站点拥堵情况 (前10):")
    for i, (station_id, sc) in enumerate(list(result.station_congestion.items())[:10]):
        logger.info(f"  {i+1}. {sc.station_name} ({station_id}): {sc.congestion_index:.4f} [{sc.level}]")

    if len(result.anomalies) > 0:
        logger.info(f"\n5. 检测到的异常拥堵事件:")
        for _, row in result.anomalies.iterrows():
            logger.info(f"  - {row['station_name']}: {row['start_time']} - {row['end_time']}, "
                       f"最大拥堵: {row['max_congestion']:.4f}")
    else:
        logger.info(f"\n5. 未检测到异常拥堵事件")

    logger.info("\n6. 保存结果...")
    output_dir = data_dir / "output"
    pipeline.save_results(result, str(output_dir))
    logger.info(f"  结果已保存到: {output_dir}")

    logger.info("\n=== data-pipeline 测试通过 ===")
    return True


if __name__ == "__main__":
    success = test_pipeline()
    sys.exit(0 if success else 1)
