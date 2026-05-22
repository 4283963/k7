import networkx as nx
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any, Callable
from dataclasses import dataclass, field
import logging
from enum import Enum
import copy

from .metro_graph import MetroGraph
from .propagation_model import PropagationModel, PropagationConfig, PropagationStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FailureType(Enum):
    SINGLE_STATION = "single_station"
    LINE_SEGMENT = "line_segment"
    ENTIRE_LINE = "entire_line"
    MULTIPLE_STATIONS = "multiple_stations"
    RANDOM = "random"


@dataclass
class FailureScenario:
    scenario_id: str
    scenario_name: str
    failure_type: FailureType
    failed_stations: List[str]
    description: str = ""
    start_time: float = 0.0
    duration: float = 60.0


@dataclass
class SimulationResult:
    scenario: FailureScenario
    propagation_history: List[Dict[str, Any]]
    station_results: Dict[str, Any]
    summary: Dict[str, Any]
    metrics: Dict[str, Any] = field(default_factory=dict)


class FailureSimulator:
    """故障模拟器"""

    def __init__(
        self,
        metro_graph: MetroGraph,
        propagation_config: Optional[PropagationConfig] = None
    ):
        self.metro_graph = metro_graph
        self.propagation_config = propagation_config or PropagationConfig()
        self.scenarios: List[FailureScenario] = []
        self.results: List[SimulationResult] = []

    def create_scenario(
        self,
        scenario_id: str,
        scenario_name: str,
        failure_type: FailureType,
        failed_stations: Optional[List[str]] = None,
        line_id: Optional[str] = None,
        description: str = "",
        start_time: float = 0.0,
        duration: float = 60.0
    ) -> FailureScenario:
        """创建故障场景"""
        if failed_stations is None:
            if failure_type == FailureType.ENTIRE_LINE and line_id:
                failed_stations = self.metro_graph.get_stations_by_line(line_id)
            elif failure_type == FailureType.RANDOM:
                all_stations = list(self.metro_graph.stations.keys())
                num_failed = max(1, len(all_stations) // 10)
                failed_stations = np.random.choice(all_stations, num_failed, replace=False).tolist()
            else:
                raise ValueError("failed_stations must be provided for this failure type")

        scenario = FailureScenario(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            failure_type=failure_type,
            failed_stations=failed_stations,
            description=description,
            start_time=start_time,
            duration=duration
        )

        self.scenarios.append(scenario)
        logger.info(f"Created scenario: {scenario_name} with {len(failed_stations)} failed stations")
        return scenario

    def create_line_failure_scenario(
        self,
        scenario_id: str,
        line_id: str,
        start_station: Optional[str] = None,
        end_station: Optional[str] = None
    ) -> FailureScenario:
        """创建线路故障场景"""
        stations = self.metro_graph.get_stations_by_line(line_id)

        if start_station and end_station:
            try:
                start_idx = stations.index(start_station)
                end_idx = stations.index(end_station)
                if start_idx > end_idx:
                    start_idx, end_idx = end_idx, start_idx
                failed_stations = stations[start_idx:end_idx + 1]
                failure_type = FailureType.LINE_SEGMENT
                scenario_name = f"线路{line_id}段故障: {start_station}-{end_station}"
            except ValueError:
                logger.warning("Stations not found in line, using entire line")
                failed_stations = stations
                failure_type = FailureType.ENTIRE_LINE
                scenario_name = f"线路{line_id}全线故障"
        else:
            failed_stations = stations
            failure_type = FailureType.ENTIRE_LINE
            scenario_name = f"线路{line_id}全线故障"

        return self.create_scenario(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            failure_type=failure_type,
            failed_stations=failed_stations,
            description=f"线路{line_id}故障，影响{len(failed_stations)}个站点"
        )

    def run_simulation(
        self,
        scenario: FailureScenario,
        base_congestion: Optional[Dict[str, float]] = None,
        max_steps: Optional[int] = None
    ) -> SimulationResult:
        """运行单个故障场景模拟"""
        logger.info(f"Running simulation for scenario: {scenario.scenario_name}")

        model = PropagationModel(self.metro_graph.graph, self.propagation_config)
        propagation_history = model.simulate(
            scenario.failed_stations,
            base_congestion,
            max_steps
        )

        station_results = model.export_simulation_results()['station_results']

        affected_times = []
        for sid, result in station_results.items():
            if result['affected_time'] is not None:
                affected_times.append(result['affected_time'])

        propagation_speed = 0.0
        if len(affected_times) > 1:
            propagation_speed = (len(affected_times) - 1) / (max(affected_times) - min(affected_times) + 1e-6)

        summary = {
            'total_stations': len(station_results),
            'failed_stations': len(scenario.failed_stations),
            'total_affected': sum(
                1 for r in station_results.values()
                if r['final_status'] != 'normal'
            ),
            'total_failed_final': sum(
                1 for r in station_results.values()
                if r['final_status'] == 'failed'
            ),
            'total_congested_final': sum(
                1 for r in station_results.values()
                if r['final_status'] == 'congested'
            ),
            'max_congestion_reached': max(
                r['max_congestion'] for r in station_results.values()
            ),
            'avg_propagation_time': float(np.mean(affected_times)) if affected_times else 0.0,
            'propagation_speed': float(propagation_speed),
            'coverage_ratio': sum(
                1 for r in station_results.values()
                if r['final_status'] != 'normal'
            ) / len(station_results)
        }

        metrics = self._calculate_impact_metrics(station_results, scenario)

        result = SimulationResult(
            scenario=scenario,
            propagation_history=propagation_history,
            station_results=station_results,
            summary=summary,
            metrics=metrics
        )

        self.results.append(result)
        logger.info(f"Simulation completed. Total affected: {summary['total_affected']}")
        return result

    def _calculate_impact_metrics(
        self,
        station_results: Dict[str, Any],
        scenario: FailureScenario
    ) -> Dict[str, Any]:
        """计算影响指标"""
        transfer_impacted = 0
        transfer_total = len(self.metro_graph.transfer_stations)

        for transfer_station in self.metro_graph.transfer_stations:
            if transfer_station in station_results:
                result = station_results[transfer_station]
                if result['final_status'] != 'normal':
                    transfer_impacted += 1

        line_impacts = {}
        for line_id, stations in self.metro_graph.lines.items():
            affected_count = sum(
                1 for sid in stations
                if sid in station_results and station_results[sid]['final_status'] != 'normal'
            )
            line_impacts[line_id] = {
                'total_stations': len(stations),
                'affected_stations': affected_count,
                'impact_ratio': affected_count / len(stations) if stations else 0
            }

        return {
            'transfer_stations_impacted': transfer_impacted,
            'transfer_stations_total': transfer_total,
            'transfer_impact_ratio': transfer_impacted / transfer_total if transfer_total > 0 else 0,
            'line_impacts': line_impacts,
            'most_affected_lines': sorted(
                line_impacts.items(),
                key=lambda x: x[1]['impact_ratio'],
                reverse=True
            )[:5]
        }

    def run_batch_simulations(
        self,
        scenarios: Optional[List[FailureScenario]] = None,
        base_congestion: Optional[Dict[str, float]] = None
    ) -> List[SimulationResult]:
        """批量运行多个场景模拟"""
        scenarios = scenarios or self.scenarios
        results = []

        for scenario in scenarios:
            result = self.run_simulation(scenario, base_congestion)
            results.append(result)

        return results

    def compare_scenarios(
        self,
        scenario_ids: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """比较多个场景的结果"""
        if scenario_ids:
            results = [r for r in self.results if r.scenario.scenario_id in scenario_ids]
        else:
            results = self.results

        comparison_data = []
        for result in results:
            comparison_data.append({
                'scenario_id': result.scenario.scenario_id,
                'scenario_name': result.scenario.scenario_name,
                'failure_type': result.scenario.failure_type.value,
                'initial_failed_stations': len(result.scenario.failed_stations),
                'total_affected': result.summary['total_affected'],
                'coverage_ratio': result.summary['coverage_ratio'],
                'max_congestion': result.summary['max_congestion_reached'],
                'transfer_impact_ratio': result.metrics.get('transfer_impact_ratio', 0)
            })

        return pd.DataFrame(comparison_data)

    def get_result(self, scenario_id: str) -> Optional[SimulationResult]:
        """获取指定场景的结果"""
        for result in self.results:
            if result.scenario.scenario_id == scenario_id:
                return result
        return None

    def export_all_results(self) -> Dict[str, Any]:
        """导出所有结果"""
        return {
            'scenarios': [
                {
                    'scenario_id': s.scenario_id,
                    'scenario_name': s.scenario_name,
                    'failure_type': s.failure_type.value,
                    'failed_stations': s.failed_stations,
                    'description': s.description
                }
                for s in self.scenarios
            ],
            'results': [
                {
                    'scenario_id': r.scenario.scenario_id,
                    'summary': r.summary,
                    'metrics': r.metrics
                }
                for r in self.results
            ]
        }
