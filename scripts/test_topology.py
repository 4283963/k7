#!/usr/bin/env python3
"""测试 topology-engine 模块"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from topology_engine import MetroGraph, FailureSimulator, GraphAnalyzer, PropagationConfig
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_topology_engine():
    """测试拓扑引擎模块"""
    data_dir = Path(__file__).parent.parent / "data"
    stations_file = data_dir / "stations.csv"
    edges_file = data_dir / "edges.csv"

    if not stations_file.exists() or not edges_file.exists():
        logger.error("网络拓扑数据文件不存在")
        logger.info("请先运行 generate_sample_data.py 生成示例数据")
        return False

    logger.info("=== 测试 topology-engine 模块 ===")

    import pandas as pd
    stations_df = pd.read_csv(stations_file)
    edges_df = pd.read_csv(edges_file)

    logger.info("\n1. 构建地铁网络图...")
    metro_graph = MetroGraph()
    metro_graph.load_from_dataframes(stations_df, edges_df)

    logger.info(f"  站点数: {len(metro_graph)}")
    logger.info(f"  边数: {metro_graph.graph.number_of_edges()}")
    logger.info(f"  线路数: {len(metro_graph.lines)}")
    logger.info(f"  换乘站数: {len(metro_graph.transfer_stations)}")

    logger.info("\n2. 测试路径计算...")
    stations = list(metro_graph.stations.keys())
    if len(stations) >= 2:
        source, target = stations[0], stations[-1]
        path = metro_graph.get_shortest_path(source, target)
        path_length = metro_graph.get_path_length(path)
        logger.info(f"  从 {source} 到 {target} 的最短路径: {path}")
        logger.info(f"  路径长度: {path_length:.2f} 分钟")

    logger.info("\n3. 测试图分析器...")
    analyzer = GraphAnalyzer(metro_graph.graph)
    metrics = analyzer.compute_basic_metrics()
    logger.info(f"  网络直径: {metrics.diameter}")
    logger.info(f"  平均度: {metrics.average_degree:.4f}")
    logger.info(f"  网络密度: {metrics.density:.4f}")
    logger.info(f"  聚类系数: {metrics.clustering_coefficient:.4f}")

    logger.info("\n4. 识别关键站点 (前5)...")
    critical_stations = analyzer.identify_critical_stations(top_n=5)
    for cs in critical_stations:
        logger.info(f"  #{cs.ranking} {cs.station_name}: {cs.criticality_score:.4f} - {', '.join(cs.reasons)}")

    logger.info("\n5. 创建故障模拟器...")
    config = PropagationConfig(
        transfer_impact_factor=0.4,
        neighbor_impact_factor=0.3,
        congestion_threshold=0.6,
        failure_threshold=0.9
    )
    simulator = FailureSimulator(metro_graph, config)

    logger.info("\n6. 创建故障场景...")
    failed_station = metro_graph.transfer_stations[0] if metro_graph.transfer_stations else stations[0]
    scenario = simulator.create_scenario(
        scenario_id="test_001",
        scenario_name=f"测试场景: {failed_station} 故障",
        failure_type="single_station",
        failed_stations=[failed_station],
        description=f"模拟 {failed_station} 站点发生故障"
    )
    logger.info(f"  场景已创建: {scenario.scenario_name}")

    logger.info("\n7. 运行故障传播模拟...")
    result = simulator.run_simulation(scenario, max_steps=15)

    logger.info(f"\n8. 模拟结果摘要:")
    logger.info(f"  初始故障站点数: {result.summary['failed_stations']}")
    logger.info(f"  最终受影响站点数: {result.summary['total_affected']}")
    logger.info(f"  覆盖比例: {result.summary['coverage_ratio']:.2%}")
    logger.info(f"  最大拥堵值: {result.summary['max_congestion_reached']:.4f}")
    logger.info(f"  平均传播时间: {result.summary['avg_propagation_time']:.2f} 步")

    logger.info(f"\n9. 传播过程:")
    for step in result.propagation_history:
        logger.info(f"  Step {step['time_step']:2d}: 故障={step['failed_stations']:2d}, "
                    f"拥堵={step['congested_stations']:2d}, 受影响={step['affected_stations']:2d}, "
                    f"正常={step['normal_stations']:2d}")

    logger.info("\n10. 保存网络图...")
    output_path = data_dir / "network_graph.json"
    metro_graph.save_to_json(str(output_path))
    logger.info(f"  网络图已保存到: {output_path}")

    logger.info("\n=== topology-engine 测试通过 ===")
    return True


if __name__ == "__main__":
    success = test_topology_engine()
    sys.exit(0 if success else 1)
