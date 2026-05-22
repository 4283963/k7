# 地铁故障传播分析系统

一套完整的地铁网络故障传播分析系统，用于分析地铁线路发生故障后，客运压力如何通过换乘站向全网拓扑结构扩散。

## 系统架构

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  data-pipeline  │────▶│ topology-engine │────▶│   visual-web    │
│  数据处理管线    │     │  拓扑与传播引擎  │     │  可视化前端     │
└─────────────────┘     └─────────────────┘     └─────────────────┘
          │                        │                        │
          └────────────────────────┼────────────────────────┘
                                   ▼
                        ┌─────────────────┐
                        │   API 服务层     │
                        │   FastAPI       │
                        └─────────────────┘
```

## 技术栈

### 后端
- **Python 3.9+** - 核心开发语言
- **FastAPI** - 高性能 Web 框架
- **Uvicorn** - ASGI 服务器
- **NetworkX** - 图论与网络分析
- **Pandas** - 数据处理与分析
- **NumPy** - 数值计算
- **SciPy** - 科学计算
- **Pydantic** - 数据验证

### 前端
- **Vue 3** - 渐进式 JavaScript 框架
- **TypeScript** - 类型安全
- **Vite** - 下一代前端构建工具
- **Apache ECharts** - 数据可视化图表库
- **AntV G6** - 图可视化引擎
- **Element Plus** - UI 组件库
- **Pinia** - 状态管理
- **Vue Router** - 路由管理
- **Axios** - HTTP 客户端

## 项目结构

```
k7/
├── data_pipeline/              # 数据处理管线模块
│   ├── __init__.py
│   ├── data_cleaner.py         # AFC 数据清洗器
│   ├── congestion_calculator.py # 拥堵指数计算器
│   └── pipeline.py             # 完整处理管线
├── topology_engine/            # 拓扑引擎模块
│   ├── __init__.py
│   ├── metro_graph.py          # 地铁网络图构建
│   ├── propagation_model.py    # 故障传播模型
│   ├── failure_simulator.py    # 故障场景模拟器
│   └── graph_analyzer.py       # 图分析器
├── api/                        # 后端 API 服务
│   ├── __init__.py
│   ├── main.py                 # FastAPI 主应用
│   └── schemas.py              # Pydantic 数据模型
├── visual-web/                 # 前端可视化应用
│   ├── src/
│   │   ├── views/              # 页面组件
│   │   │   ├── Dashboard.vue    # 数据概览
│   │   │   ├── Topology.vue     # 网络拓扑
│   │   │   ├── Simulation.vue   # 故障模拟
│   │   │   ├── Analysis.vue     # 分析报告
│   │   │   └── DataManagement.vue # 数据管理
│   │   ├── stores/             # Pinia 状态管理
│   │   ├── api/                # API 封装
│   │   ├── router/             # 路由配置
│   │   ├── App.vue
│   │   └── main.ts
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
├── scripts/                    # 工具脚本
│   ├── generate_sample_data.py # 生成示例数据
│   ├── test_pipeline.py        # 测试 data-pipeline
│   ├── test_topology.py        # 测试 topology-engine
│   └── run_all_tests.sh        # 一键测试
├── data/                       # 数据目录
│   ├── stations.csv            # 站点数据
│   ├── edges.csv               # 线路边数据
│   ├── afc_sample.csv          # AFC 刷卡示例数据
│   ├── network_graph.json      # 网络图数据
│   └── output/                 # 处理结果输出
├── requirements.txt            # Python 依赖
└── README.md                   # 项目说明
```

## 核心功能

### 1. data-pipeline 模块
- **数据清洗**: 处理 AFC 刷卡原始数据，包含 schema 验证、缺失值处理、去重、时间解析
- **流量计算**: 按时间窗口统计各站点出入闸流量
- **拥堵指数**: 计算站点拥堵指数（0-1），包含历史基准对比、阈值分级
- **异常检测**: 识别异常拥堵事件（基于 3σ 原则）

### 2. topology-engine 模块
- **网络图构建**: 基于 NetworkX 构建地铁有向加权图
- **路径计算**: 最短路径、K 最短路径、旅行时间估算
- **中心性分析**: 度中心性、介数中心性、接近中心性、特征向量中心性
- **故障传播模型**:
  - 换乘站放大效应
  - 邻接影响扩散
  - 拥堵状态流转
  - 时间序列模拟
- **关键站点识别**: 基于综合评分识别网络关键节点
- **场景模拟**: 支持单点故障、多点故障、线路故障三种模式

### 3. visual-web 前端
- **Dashboard 数据概览**: 实时客流统计、拥堵热力图、站点拥堵排名
- **Topology 网络拓扑**: AntV G6 交互式力导向图、线路筛选、布局切换
- **Simulation 故障模拟**: 动态传播动画、时间轴控制、传播趋势图表
- **Analysis 分析报告**: 关键站点分析、网络健壮性评估、故障影响分析
- **Data Management 数据管理**: AFC 数据上传、处理任务管理

## 快速开始

### 1. 环境准备

```bash
# 克隆项目
cd /path/to/k7

# 安装 Python 依赖
pip install -r requirements.txt

# 安装前端依赖
cd visual-web
npm install
```

### 2. 生成示例数据

```bash
# 生成 5 条线路、33 个站点、5000 条 AFC 刷卡记录
python3 scripts/generate_sample_data.py --afc-records 5000
```

### 3. 运行测试

```bash
# 测试 data-pipeline 模块
python3 scripts/test_pipeline.py

# 测试 topology-engine 模块
python3 scripts/test_topology.py

# 一键运行所有测试
bash scripts/run_all_tests.sh
```

### 4. 启动后端服务

```bash
# 启动 FastAPI 服务 (端口 8001)
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload
```

API 文档: http://localhost:8001/docs

### 5. 启动前端服务

```bash
cd visual-web
npm run dev
```

前端地址: http://localhost:5173

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 健康检查 |
| GET | `/api/health` | 服务状态 |
| POST | `/api/topology/load` | 加载网络拓扑 |
| GET | `/api/topology` | 获取拓扑数据 |
| POST | `/api/simulation/scenario` | 创建故障场景 |
| POST | `/api/simulation/run` | 运行故障模拟 |
| GET | `/api/simulation/results/{id}` | 获取模拟结果 |
| GET | `/api/analysis/report` | 获取分析报告 |
| GET | `/api/analysis/centrality` | 获取中心性指标 |
| POST | `/api/pipeline/upload` | 上传 AFC 数据 |
| POST | `/api/pipeline/analyze` | 运行拥堵分析 |

## 故障传播模型算法

### 传播规则
1. **初始状态**: 故障站点 → `failed`，其他站点 → `normal`
2. **邻接影响**: 故障站点的邻居站点按概率转为 `congested`
3. **换乘放大**: 换乘站的邻接影响概率 × 1.5
4. **拥堵升级**: `congested` 站点连续 2 步拥堵 → `failed`
5. **恢复机制**: 每步有 10% 概率从 `congested` → `normal`

### 拥堵指数计算
```
congestion_index = (current_flow - baseline_flow) / (capacity - baseline_flow)

等级划分:
- normal: [0, 0.3)
- moderate: [0.3, 0.6)
- heavy: [0.6, 0.8)
- severe: [0.8, 1.0]
```

## 数据格式

### stations.csv
| 字段 | 类型 | 说明 |
|------|------|------|
| station_id | string | 站点唯一标识 |
| name | string | 站点名称 |
| line_id | string | 所属线路 |
| is_transfer | boolean | 是否换乘站 |
| latitude | float | 纬度 |
| longitude | float | 经度 |

### edges.csv
| 字段 | 类型 | 说明 |
|------|------|------|
| source | string | 起点站点 ID |
| target | string | 终点站点 ID |
| line_id | string | 所属线路 |
| travel_time | float | 旅行时间（分钟） |
| distance | float | 距离（公里） |

### AFC 刷卡数据
| 字段 | 类型 | 说明 |
|------|------|------|
| card_id | string | 票卡 ID |
| station_id | string | 站点 ID |
| transaction_type | string | entry/exit |
| transaction_time | datetime | 交易时间 |
| line_id | string | 线路 ID |

## 扩展开发

### 添加新的传播规则
在 `topology_engine/propagation_model.py` 中修改 `propagate_one_step` 方法：

```python
def propagate_one_step(self, current_states: Dict[str, StationState]) -> Dict[str, StationState]:
    # 自定义传播逻辑
    pass
```

### 自定义可视化组件
在 `visual-web/src/components/` 中创建新的 Vue 组件，参考现有 G6 和 ECharts 集成方式。

## License

MIT License
