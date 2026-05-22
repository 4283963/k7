import networkx as nx
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
import logging
from enum import Enum

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PropagationStatus(Enum):
    NORMAL = 0
    AFFECTED = 1
    CONGESTED = 2
    FAILED = 3

    @property
    def value_str(self) -> str:
        return {
            0: 'normal',
            1: 'affected',
            2: 'congested',
            3: 'failed'
        }[self.value]


@dataclass
class StationState:
    station_id: str
    status: PropagationStatus = PropagationStatus.NORMAL
    congestion_level: float = 0.0
    affected_time: Optional[float] = None
    recovery_time: Optional[float] = None
    passenger_inflow: float = 0.0
    passenger_outflow: float = 0.0
    queuing_passengers: float = 0.0
    history: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class PropagationConfig:
    transfer_impact_factor: float = 0.3
    neighbor_impact_factor: float = 0.2
    congestion_threshold: float = 0.6
    failure_threshold: float = 0.9
    recovery_rate: float = 0.1
    max_propagation_steps: int = 20
    passenger_decay_factor: float = 0.8
    delay_multiplier: float = 1.5


class OptimizedPropagationModel:
    """优化后的故障传播模型 - 使用 CSR 稀疏矩阵和高效字典结构"""

    def __init__(
        self,
        graph: nx.Graph,
        config: Optional[PropagationConfig] = None
    ):
        self.graph = graph
        self.config = config or PropagationConfig()
        self.states: Dict[str, StationState] = {}
        self.propagation_history: List[Dict[str, Any]] = []

        self._station_list: List[str] = []
        self._station_to_idx: Dict[str, int] = {}
        self._idx_to_station: Dict[int, str] = {}
        self._adj_csr: Optional[csr_matrix] = None
        self._neighbor_cache: Dict[int, List[int]] = {}
        self._edge_weights: Dict[Tuple[int, int], float] = {}
        self._is_transfer_arr: Optional[np.ndarray] = None
        self._transfer_lines_arr: Optional[List[List[str]]] = None
        self._line_id_arr: Optional[List[str]] = None
        self._capacity_arr: Optional[np.ndarray] = None

        self._build_optimized_structures()
        self._initialize_states()

    def _build_optimized_structures(self) -> None:
        """构建优化的数据结构：CSR 邻接矩阵、索引映射、缓存等"""
        logger.info("Building optimized graph structures...")

        self._station_list = list(self.graph.nodes())
        n = len(self._station_list)
        self._station_to_idx = {sid: i for i, sid in enumerate(self._station_list)}
        self._idx_to_station = {i: sid for i, sid in enumerate(self._station_list)}

        row = []
        col = []
        data = []

        self._is_transfer_arr = np.zeros(n, dtype=bool)
        self._transfer_lines_arr = [[] for _ in range(n)]
        self._line_id_arr = [''] * n
        self._capacity_arr = np.ones(n) * 1000

        for i, sid in enumerate(self._station_list):
            node_data = self.graph.nodes[sid]
            self._is_transfer_arr[i] = node_data.get('is_transfer', False)
            self._transfer_lines_arr[i] = node_data.get('transfer_lines', [])
            self._line_id_arr[i] = node_data.get('line_id', '')
            self._capacity_arr[i] = node_data.get('design_capacity', 1000)

            neighbors = list(self.graph.neighbors(sid))
            neighbor_indices = []
            for neighbor_sid in neighbors:
                j = self._station_to_idx[neighbor_sid]
                edge_data = self.graph[sid][neighbor_sid]
                weight = 1.0 / (edge_data.get('travel_time', 2.0) + 1e-6)

                row.append(i)
                col.append(j)
                data.append(weight)

                neighbor_indices.append(j)
                self._edge_weights[(i, j)] = weight
                self._edge_weights[(j, i)] = weight

            self._neighbor_cache[i] = neighbor_indices

        self._adj_csr = csr_matrix(
            (data, (row, col)),
            shape=(n, n),
            dtype=np.float32
        )

        logger.info(f"Built optimized structures for {n} stations")

    def _initialize_states(self) -> None:
        """使用向量化操作初始化所有站点状态"""
        n = len(self._station_list)
        for i in range(n):
            sid = self._idx_to_station[i]
            self.states[sid] = StationState(station_id=sid)

    def set_initial_failure(
        self,
        failed_stations: List[str],
        failure_time: float = 0.0
    ) -> None:
        """设置初始故障站点"""
        logger.info(f"Setting initial failure at stations: {failed_stations}")

        for station_id in failed_stations:
            if station_id in self.states:
                self.states[station_id].status = PropagationStatus.FAILED
                self.states[station_id].congestion_level = 1.0
                self.states[station_id].affected_time = failure_time
                self._record_state(station_id, failure_time)

    def _get_transfer_impact_vectorized(
        self,
        failed_indices: np.ndarray,
        station_idx: int
    ) -> float:
        """向量化计算换乘影响"""
        if not self._is_transfer_arr[station_idx]:
            return 0.0

        transfer_lines = set(self._transfer_lines_arr[station_idx])
        impact = 0.0

        for failed_idx in failed_indices:
            failed_line = self._line_id_arr[failed_idx]
            if failed_line in transfer_lines:
                impact += self.config.transfer_impact_factor

        return min(impact, 1.0)

    def _get_neighbor_impact_vectorized(
        self,
        station_idx: int,
        status_arr: np.ndarray,
        congestion_arr: np.ndarray
    ) -> float:
        """使用 CSR 稀疏矩阵计算邻接影响 - 向量化版本"""
        neighbor_indices = self._neighbor_cache.get(station_idx, [])
        if not neighbor_indices:
            return 0.0

        impact = 0.0
        neighbor_impact = self.config.neighbor_impact_factor

        for j in neighbor_indices:
            weight = self._edge_weights[(station_idx, j)]
            status = status_arr[j]

            if status == 3:
                impact += weight * neighbor_impact * 2
            elif status == 2:
                impact += weight * neighbor_impact
            elif status == 1:
                impact += weight * neighbor_impact * 0.5

        return min(impact, 1.0)

    def _calculate_congestion_fast(
        self,
        station_idx: int,
        transfer_impact: float,
        neighbor_impact: float,
        base_congestion: float
    ) -> float:
        """快速计算拥堵水平"""
        congestion = base_congestion + transfer_impact + neighbor_impact

        if self._is_transfer_arr[station_idx]:
            congestion *= self.config.delay_multiplier

        return min(congestion, 1.5)

    def _update_status_fast(
        self,
        congestion: float,
        current_status: PropagationStatus
    ) -> PropagationStatus:
        """快速更新状态"""
        if current_status == PropagationStatus.FAILED:
            return PropagationStatus.FAILED

        if congestion >= self.config.failure_threshold:
            return PropagationStatus.FAILED
        elif congestion >= self.config.congestion_threshold:
            return PropagationStatus.CONGESTED
        elif congestion > 0.1:
            return PropagationStatus.AFFECTED
        else:
            return PropagationStatus.NORMAL

    def _record_state(self, station_id: str, time_step: float) -> None:
        """记录站点状态历史"""
        state = self.states[station_id]
        state.history.append({
            'time': time_step,
            'status': state.status.value_str,
            'congestion_level': state.congestion_level,
            'queuing_passengers': state.queuing_passengers
        })

    def _build_status_array(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """构建用于向量化计算的状态数组"""
        n = len(self._station_list)
        status_arr = np.zeros(n, dtype=np.int8)
        congestion_arr = np.zeros(n, dtype=np.float32)
        affected_time_arr = np.full(n, np.nan, dtype=np.float32)

        for i, sid in enumerate(self._station_list):
            state = self.states[sid]
            status_arr[i] = state.status.value
            congestion_arr[i] = state.congestion_level
            if state.affected_time is not None:
                affected_time_arr[i] = state.affected_time

        return status_arr, congestion_arr, affected_time_arr

    def step(
        self,
        time_step: float,
        base_congestion: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """执行一步传播模拟 - 优化版本"""
        base_congestion = base_congestion or {}
        n = len(self._station_list)

        status_arr, congestion_arr, affected_time_arr = self._build_status_array()

        failed_indices = np.where(status_arr == 3)[0]
        failed_stations = [self._idx_to_station[i] for i in failed_indices]

        base_arr = np.zeros(n, dtype=np.float32)
        for sid, val in base_congestion.items():
            if sid in self._station_to_idx:
                base_arr[self._station_to_idx[sid]] = val

        new_status = status_arr.copy()
        new_congestion = congestion_arr.copy()
        new_affected = affected_time_arr.copy()

        for i in range(n):
            if status_arr[i] == 3:
                continue

            transfer_impact = self._get_transfer_impact_vectorized(failed_indices, i)
            neighbor_impact = self._get_neighbor_impact_vectorized(
                i, status_arr, congestion_arr
            )
            base = base_arr[i]

            new_cong_val = self._calculate_congestion_fast(
                i, transfer_impact, neighbor_impact, base
            )

            if status_arr[i] != 0:
                new_cong_val = max(
                    new_cong_val,
                    congestion_arr[i] * self.config.passenger_decay_factor
                )

            new_congestion[i] = new_cong_val

            old_status = PropagationStatus(status_arr[i])
            new_status_enum = self._update_status_fast(new_cong_val, old_status)

            new_status[i] = new_status_enum.value

            if new_status_enum != PropagationStatus.NORMAL and np.isnan(affected_time_arr[i]):
                new_affected[i] = time_step

            sid = self._idx_to_station[i]
            state = self.states[sid]
            state.status = new_status_enum
            state.congestion_level = new_cong_val
            if new_affected[i] != affected_time_arr[i]:
                state.affected_time = float(new_affected[i]) if not np.isnan(new_affected[i]) else None
            state.queuing_passengers *= self.config.passenger_decay_factor
            self._record_state(sid, time_step)

        failed_count = int(np.sum(new_status == 3))
        congested_count = int(np.sum(new_status == 2))
        affected_count = int(np.sum(new_status == 1))
        normal_count = n - failed_count - congested_count - affected_count

        step_result = {
            'time_step': time_step,
            'total_stations': n,
            'failed_stations': failed_count,
            'congested_stations': congested_count,
            'affected_stations': affected_count + congested_count,
            'normal_stations': normal_count,
            'avg_congestion': float(np.mean(new_congestion)),
            'max_congestion': float(np.max(new_congestion))
        }

        self.propagation_history.append(step_result)
        return step_result

    def simulate(
        self,
        failed_stations: List[str],
        base_congestion: Optional[Dict[str, float]] = None,
        max_steps: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """执行完整的故障传播模拟"""
        max_steps = max_steps or self.config.max_propagation_steps

        self._initialize_states()
        self.set_initial_failure(failed_stations)
        self.propagation_history = []

        logger.info(f"Starting propagation simulation for {max_steps} steps...")

        for step_num in range(1, max_steps + 1):
            result = self.step(step_num, base_congestion)
            logger.info(
                f"Step {step_num}: Failed={result['failed_stations']}, "
                f"Congested={result['congested_stations']}, "
                f"Affected={result['affected_stations']}"
            )

            if result['failed_stations'] == len(self._station_list):
                logger.info("All stations failed, stopping simulation")
                break

            if step_num > 5 and result['affected_stations'] == 0:
                logger.info("No new affected stations, stopping simulation")
                break

        logger.info("Simulation completed")
        return self.propagation_history

    def get_affected_stations_at_time(
        self,
        time_step: float
    ) -> List[str]:
        """获取特定时间步受影响的站点"""
        return [
            sid for sid, state in self.states.items()
            if state.affected_time is not None and state.affected_time <= time_step
        ]

    def get_propagation_path(self, target_station: str) -> List[str]:
        """获取故障传播到目标站点的路径"""
        state = self.states.get(target_station)
        if not state or state.affected_time is None:
            return []

        paths = []
        for failed_station in [
            sid for sid, s in self.states.items()
            if s.status == PropagationStatus.FAILED and s.affected_time == 0
        ]:
            try:
                path = nx.shortest_path(self.graph, failed_station, target_station)
                paths.append(path)
            except nx.NetworkXNoPath:
                continue

        if not paths:
            return []

        return min(paths, key=len)

    def export_simulation_results(self) -> Dict[str, Any]:
        """导出模拟结果"""
        station_results = {}
        for station_id, state in self.states.items():
            station_results[station_id] = {
                'station_id': station_id,
                'station_name': self.graph.nodes[station_id].get('station_name', station_id),
                'line_id': self.graph.nodes[station_id].get('line_id', ''),
                'final_status': state.status.value_str,
                'max_congestion': max(h['congestion_level'] for h in state.history) if state.history else 0,
                'affected_time': state.affected_time,
                'recovery_time': state.recovery_time,
                'history': state.history
            }

        return {
            'config': {
                'transfer_impact_factor': self.config.transfer_impact_factor,
                'neighbor_impact_factor': self.config.neighbor_impact_factor,
                'congestion_threshold': self.config.congestion_threshold,
                'failure_threshold': self.config.failure_threshold
            },
            'propagation_history': self.propagation_history,
            'station_results': station_results
        }


PropagationModel = OptimizedPropagationModel
