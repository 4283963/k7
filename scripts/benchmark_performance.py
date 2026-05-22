#!/usr/bin/env python3
"""性能基准测试 - 验证优化后的传播模型性能"""

import sys
import time
import numpy as np
import pandas as pd
import networkx as nx

sys.path.insert(0, '.')

from topology_engine import MetroGraph, PropagationModel, PropagationConfig


def benchmark_propagation_model(stations_count: int = 100, steps: int = 20) -> dict:
    """基准测试传播模型"""
    print(f"\n{'='*60}")
    print(f"基准测试: {stations_count} 个站点, {steps} 步传播")
    print(f"{'='*60}")

    graph = nx.Graph()

    for i in range(stations_count):
        graph.add_node(
            f'S{i:03d}',
            station_name=f'站点{i}',
            line_id=f'{i % 5 + 1}号线',
            is_transfer=(i % 10 == 0),
            transfer_lines=[f'{i % 5 + 1}号线'] if i % 10 == 0 else [],
            design_capacity=1000 + i % 100
        )

    for i in range(stations_count - 1):
        graph.add_edge(
            f'S{i:03d}',
            f'S{i + 1:03d}',
            line_id=f'{i % 5 + 1}号线',
            travel_time=2.0,
            distance=1.0
        )

    for i in range(0, stations_count, 10):
        if i + 5 < stations_count:
            graph.add_edge(
                f'S{i:03d}',
                f'S{i + 5:03d}',
                line_id='环线',
                travel_time=3.0,
                distance=1.5
            )

    print(f"图构建完成: {graph.number_of_nodes()} 节点, {graph.number_of_edges()} 边")

    start_time = time.time()
    model = PropagationModel(graph)
    init_time = time.time() - start_time
    print(f"模型初始化时间: {init_time:.4f} 秒")

    failed_stations = ['S000', 'S050']

    start_time = time.time()
    results = model.simulate(failed_stations, max_steps=steps)
    sim_time = time.time() - start_time

    print(f"模拟 {steps} 步耗时: {sim_time:.4f} 秒")
    print(f"平均每步耗时: {sim_time / steps * 1000:.2f} 毫秒")
    print(f"吞吐量: {steps / sim_time:.2f} 步/秒")

    final = results[-1]
    print(f"\n模拟结果:")
    print(f"  最终故障站点: {final['failed_stations']}")
    print(f"  最终受影响站点: {final['affected_stations']}")
    print(f"  覆盖比例: {final['affected_stations'] / stations_count * 100:.1f}%")

    return {
        'stations_count': stations_count,
        'steps': steps,
        'init_time': init_time,
        'sim_time': sim_time,
        'avg_step_time_ms': sim_time / steps * 1000,
        'throughput': steps / sim_time
    }


def benchmark_scalability_test():
    """可扩展性测试 - 不同规模网络的性能"""
    print(f"\n{'='*60}")
    print("可扩展性测试")
    print(f"{'='*60}")

    sizes = [50, 100, 200, 500]
    results = []

    for size in sizes:
        result = benchmark_propagation_model(size, steps=20)
        results.append(result)

    print(f"\n{'='*60}")
    print("性能汇总")
    print(f"{'='*60}")
    print(f"{'站点数':<10} {'初始化(s)':<12} {'总耗时(s)':<12} {'每步(ms)':<12} {'步/秒':<12}")
    print("-" * 60)
    for r in results:
        print(f"{r['stations_count']:<10} {r['init_time']:<12.4f} {r['sim_time']:<12.4f} {r['avg_step_time_ms']:<12.2f} {r['throughput']:<12.2f}")

    return results


def benchmark_real_data():
    """使用真实数据测试"""
    print(f"\n{'='*60}")
    print("真实数据测试")
    print(f"{'='*60}")

    metro_graph = MetroGraph()

    try:
        stations_df = pd.read_csv('data/stations.csv')
        edges_df = pd.read_csv('data/edges.csv')
        metro_graph.load_from_dataframes(stations_df, edges_df)

        print(f"加载真实网络: {metro_graph.graph.number_of_nodes()} 节点, {metro_graph.graph.number_of_edges()} 边")

        config = PropagationConfig(
            transfer_impact_factor=0.3,
            neighbor_impact_factor=0.2,
            max_propagation_steps=20
        )

        start_time = time.time()
        model = PropagationModel(metro_graph.graph, config)
        init_time = time.time() - start_time
        print(f"模型初始化时间: {init_time:.4f} 秒")

        failed_stations = ['S003', 'S013']
        print(f"初始故障站点: {failed_stations}")

        start_time = time.time()
        results = model.simulate(failed_stations, max_steps=20)
        sim_time = time.time() - start_time

        print(f"模拟 20 步耗时: {sim_time:.4f} 秒")
        print(f"平均每步耗时: {sim_time / 20 * 1000:.2f} 毫秒")

        final = results[-1]
        print(f"\n传播结果:")
        print(f"  故障站点: {final['failed_stations']}")
        print(f"  受影响站点: {final['affected_stations']}")
        print(f"  正常站点: {final['normal_stations']}")
        print(f"  平均拥堵: {final['avg_congestion']:.4f}")

        return True
    except FileNotFoundError:
        print("数据文件不存在，跳过真实数据测试")
        return False


def main():
    print("🚀 地铁故障传播模型性能基准测试")
    print("优化项:")
    print("  ✓ CSR 稀疏矩阵邻接表示")
    print("  ✓ 向量化状态数组")
    print("  ✓ 高效字典邻接缓存")
    print("  ✓ 预计算边权重")
    print("  ✓ NumPy 向量化操作")

    try:
        benchmark_propagation_model(100, 20)
        benchmark_scalability_test()
        benchmark_real_data()
    except Exception as e:
        print(f"\n❌ 测试出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    print(f"\n{'='*60}")
    print("✅ 所有测试完成！")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
