<template>
  <div class="simulation">
    <el-row :gutter="20">
      <el-col :span="8">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Setting /></el-icon>
            创建故障场景
          </div>
          <el-form :model="scenarioForm" label-width="100px" size="small">
            <el-form-item label="场景ID">
              <el-input v-model="scenarioForm.scenario_id" placeholder="输入场景ID" />
            </el-form-item>
            <el-form-item label="场景名称">
              <el-input v-model="scenarioForm.scenario_name" placeholder="输入场景名称" />
            </el-form-item>
            <el-form-item label="故障类型">
              <el-select v-model="scenarioForm.failure_type" placeholder="选择故障类型">
                <el-option label="单站故障" value="single_station" />
                <el-option label="线路区段故障" value="line_segment" />
                <el-option label="全线故障" value="entire_line" />
                <el-option label="多站故障" value="multiple_stations" />
              </el-select>
            </el-form-item>
            <el-form-item label="故障站点">
              <el-select
                v-model="scenarioForm.failed_stations"
                multiple
                filterable
                placeholder="选择故障站点"
                style="width: 100%"
              >
                <el-option
                  v-for="station in metroStore.stations"
                  :key="station.id"
                  :label="station.name"
                  :value="station.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="描述">
              <el-input
                v-model="scenarioForm.description"
                type="textarea"
                :rows="3"
                placeholder="场景描述"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="createScenario" :loading="metroStore.isLoading">
                创建场景
              </el-button>
            </el-form-item>
          </el-form>
        </div>

        <div class="card mt-20">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><List /></el-icon>
            已有场景
          </div>
          <el-table :data="metroStore.scenarios" size="small" max-height="250">
            <el-table-column prop="scenario_id" label="场景ID" width="100" />
            <el-table-column prop="scenario_name" label="场景名称" min-width="120" />
            <el-table-column label="操作" width="120">
              <template #default="{ row }">
                <el-button
                  size="small"
                  type="primary"
                  @click="runSimulation(row.scenario_id)"
                  :loading="metroStore.isLoading"
                >
                  运行模拟
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-col>

      <el-col :span="16">
        <div class="card">
          <div class="card-title flex justify-between">
            <span>
              <el-icon size="16" color="#409eff"><VideoPlay /></el-icon>
              传播过程可视化
            </span>
            <div v-if="metroStore.currentSimulation" class="flex gap-10">
              <el-button size="small" @click="isPlaying ? pausePlayback">
                <el-icon>{{ isPlaying ? <VideoPause /> : <VideoPlay /> }}
                {{ isPlaying ? '暂停' : '播放' }}
              </el-button>
              <el-slider
                v-model="currentStep"
                :min="0"
                :max="maxStep"
                :step="1"
                :disabled="!metroStore.currentSimulation || isPlaying"
                style="width: 200px"
              />
              <span>Step: {{ currentStep }} / {{ maxStep }}</span>
            </div>
          </div>
          <div class="g6-container" ref="simulationG6Container"></div>
        </div>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="12">
            <div class="card">
              <div class="card-title">
                <el-icon size="16" color="#409eff"><TrendCharts /></el-icon>
                传播趋势
              </div>
              <div ref="trendChartRef" class="chart-container"></div>
            </div>
          </el-col>
          <el-col :span="12">
            <div class="card">
              <div class="card-title">
                <el-icon size="16" color="#409eff"><DataAnalysis /></el-icon>
                模拟结果摘要
              </div>
              <div v-if="metroStore.currentSimulation">
                <el-descriptions :column="2" border size="small">
                  <el-descriptions-item label="受影响站点">
                    {{ metroStore.currentSimulation.summary.total_affected }}
                  </el-descriptions-item>
                  <el-descriptions-item label="覆盖比例">
                    {{ (metroStore.currentSimulation.summary.coverage_ratio * 100).toFixed(1) }}%
                  </el-descriptions-item>
                  <el-descriptions-item label="最大拥堵">
                    {{ metroStore.currentSimulation.summary.max_congestion_reached.toFixed(2)
                  </el-descriptions-item>
                  <el-descriptions-item label="平均传播时间">
                    {{ metroStore.currentSimulation.summary.avg_propagation_time.toFixed(1) }} 步
                  </el-descriptions-item>
                </el-descriptions>
              </div>
              <el-empty v-else description="请先运行模拟" />
            </div>
          </el-col>
        </el-row>
      </el-col>
    </el-row>

    <el-empty
      v-if="!metroStore.isGraphLoaded"
      description="请先在数据管理页面加载地铁网络拓扑数据"
      class="empty-state"
    >
      <el-button type="primary" @click="$router.push('/data')">去加载数据</el-button>
    </el-empty>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, nextTick, onMounted } from 'vue'
import G6 from '@antv/g6'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { useMetroStore } from '@/stores/metro'
import {
  Setting,
  List,
  VideoPlay,
  VideoPause,
  TrendCharts,
  DataAnalysis
} from '@element-plus/icons-vue'

const metroStore = useMetroStore()

const scenarioForm = reactive({
  scenario_id: '',
  scenario_name: '',
  failure_type: 'single_station',
  failed_stations: [] as string[],
  description: ''
})

const simulationG6Container = ref<HTMLElement>()
const trendChartRef = ref<HTMLElement>()
const currentStep = ref(0)
const isPlaying = ref(false)
let graph: any = null
let playbackTimer: any = null

const maxStep = ref(0)

const statusColors: Record<string, string> = {
  normal: '#67c23a',
  affected: '#e6a23c',
  congested: '#ff9800',
  failed: '#f56c6c'
}

async function createScenario() {
  if (!scenarioForm.scenario_id || !scenarioForm.scenario_name || scenarioForm.failed_stations.length === 0) {
    ElMessage.warning('请填写完整的场景信息')
    return
  }

  try {
    await metroStore.createScenario(scenarioForm)
    ElMessage.success('场景创建成功')
    scenarioForm.scenario_id = ''
    scenarioForm.scenario_name = ''
    scenarioForm.failed_stations = []
    scenarioForm.description = ''
  } catch (error) {
    ElMessage.error('场景创建失败')
  }
}

async function runSimulation(scenarioId: string) {
  try {
    await metroStore.runSimulation(scenarioId, 20)
    currentStep.value = 0
    maxStep.value = metroStore.currentSimulation?.propagation_steps.length || 0
    nextTick(() => {
      initSimulationGraph()
      initTrendChart()
    })
  } catch (error) {
    ElMessage.error('模拟运行失败')
  }
}

const simLODEnabled = ref(true)
const simCurrentZoom = ref(1)

function initSimulationGraph() {
  if (!simulationG6Container.value || !metroStore.currentSimulation) return

  if (graph) {
    graph.destroy()
  }

  const width = simulationG6Container.value.clientWidth
  const height = simulationG6Container.value.clientHeight

  const nodes = metroStore.stations.map(station => ({
    id: station.id,
    label: station.name,
    isTransfer: station.is_transfer,
    lineId: station.line_id,
    size: station.is_transfer ? 20 : 12
  }))

  const edges = metroStore.edges.map(edge => ({
    source: edge.source,
    target: edge.target,
    lineId: edge.line_id
  }))

  graph = new G6.Graph({
    container: simulationG6Container.value,
    width,
    height,
    layout: {
      type: 'force',
      preventOverlap: true,
      nodeSize: 20,
      linkDistance: 80,
      nodeStrength: -300,
      edgeStrength: 0.1,
      workerEnabled: true
    },
    renderer: 'canvas',
    fitView: true,
    fitViewPadding: 50,
    defaultNode: {
      type: 'circle',
      style: {
        fill: '#67c23a',
        stroke: '#fff',
        lineWidth: 2
      },
      labelCfg: {
        style: {
          fill: '#333',
          fontSize: 10
        },
        position: 'bottom'
      }
    },
    defaultEdge: {
      type: 'line',
      style: {
        stroke: '#999',
        lineWidth: 2,
        opacity: 0.6
      }
    },
    modes: {
      default: [
        'drag-canvas',
        {
          type: 'zoom-canvas',
          minZoom: 0.1,
          maxZoom: 5,
          optimizeZoom: 0.1
        }
      ]
    }
  })

  graph.data({ nodes, edges })
  graph.render()

  graph.on('viewportchange', (evt: any) => {
    if (evt.action === 'zoom' || evt.action === 'drag') {
      simCurrentZoom.value = graph.getZoom()
      if (simLODEnabled.value) {
        updateSimLOD()
      }
    }
  })

  graph.on('afterlayout', () => {
    if (simLODEnabled.value) {
      updateSimLOD()
    }
  })

  updateGraphByStep(currentStep.value)
}

function updateSimLOD() {
  if (!graph) return

  const zoom = graph.getZoom()
  const nodes = graph.getNodes()
  const edges = graph.getEdges()

  const LOD_LEVELS = {
    HIGH: { minZoom: 1.5, showLabels: true, showSmallNodes: true, showAllEdges: true },
    MEDIUM: { minZoom: 0.6, showLabels: true, showSmallNodes: true, showAllEdges: false },
    LOW: { minZoom: 0.3, showLabels: false, showSmallNodes: true, showAllEdges: false },
    VERY_LOW: { minZoom: 0.1, showLabels: false, showSmallNodes: false, showAllEdges: false }
  }

  let lodLevel = LOD_LEVELS.HIGH
  if (zoom < LOD_LEVELS.MEDIUM.minZoom) lodLevel = LOD_LEVELS.MEDIUM
  if (zoom < LOD_LEVELS.LOW.minZoom) lodLevel = LOD_LEVELS.LOW
  if (zoom < LOD_LEVELS.VERY_LOW.minZoom) lodLevel = LOD_LEVELS.VERY_LOW

  const bbox = simulationG6Container.value?.getBoundingClientRect()
  const viewportWidth = bbox?.width || 800
  const viewportHeight = bbox?.height || 400

  const matrix = graph.getMatrix()
  const inverseMatrix = G6.Util.invert(matrix)

  nodes.forEach((node: any) => {
    const model = node.getModel()
    const isTransfer = model.isTransfer
    const nodeSize = isTransfer ? Math.max(8, 20 * zoom) : Math.max(4, 12 * zoom)

    const center = node.getCenter()
    const transformed = G6.Util.applyMatrix([center.x, center.y], inverseMatrix)
    const inViewport = (
      transformed[0] >= -100 &&
      transformed[0] <= viewportWidth + 100 &&
      transformed[1] >= -100 &&
      transformed[1] <= viewportHeight + 100
    )

    const shouldShow = lodLevel.showSmallNodes || isTransfer
    const isVisible = inViewport && shouldShow

    if (isVisible) {
      node.show()
      graph.updateItem(node, {
        size: nodeSize,
        labelCfg: {
          style: {
            fontSize: lodLevel.showLabels ? Math.max(8, 10 * zoom) : 0,
            opacity: lodLevel.showLabels ? Math.min(1, zoom) : 0
          }
        }
      })
    } else {
      node.hide()
    }
  })

  edges.forEach((edge: any) => {
    const source = edge.getSource()
    const target = edge.getTarget()
    const sourceVisible = !source.isVisible ? false : source.get('visible')
    const targetVisible = !target.isVisible ? false : target.get('visible')

    const shouldShow = (sourceVisible && targetVisible) ||
      (lodLevel.showAllEdges && (source.getModel().isTransfer || target.getModel().isTransfer))

    if (shouldShow) {
      edge.show()
      graph.updateItem(edge, {
        style: {
          lineWidth: Math.max(0.5, 2 * zoom),
          opacity: Math.min(0.6, zoom)
        }
      })
    } else {
      edge.hide()
    }
  })

  graph.paint()
}

function updateGraphByStep(step: number) {
  if (!graph || !metroStore.currentSimulation) return

  const stepData = metroStore.currentSimulation.propagation_steps[step]
  const stationResults = metroStore.currentSimulation.station_results

  stationResults.forEach(result => {
    const node = graph.findById(result.station_id)
    if (node) {
      let status = 'normal'
      const affectedTime = result.affected_time

      if (affectedTime !== null && affectedTime <= step) {
        status = result.final_status
      }

      graph.updateItem(node, {
        style: {
          fill: statusColors[status]
        }
      })
    }
  })

  graph.paint()
}

function initTrendChart() {
  if (!trendChartRef.value || !metroStore.currentSimulation) return

  const chart = echarts.init(trendChartRef.value)
  const steps = metroStore.currentSimulation.propagation_steps

  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['故障', '拥堵', '受影响', '正常'], bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '15%', top: '10%', containLabel: true },
    xAxis: {
      type: 'category',
      data: steps.map(s => `Step ${s.time_step}`),
      boundaryGap: false
    },
    yAxis: { type: 'value', name: '站点数' },
    series: [
      {
        name: '故障',
        type: 'line',
        stack: 'total',
        areaStyle: {},
        data: steps.map(s => s.failed_stations),
        itemStyle: { color: '#f56c6c' }
      },
      {
        name: '拥堵',
        type: 'line',
        stack: 'total',
        areaStyle: {},
        data: steps.map(s => s.congested_stations),
        itemStyle: { color: '#ff9800' }
      },
      {
        name: '受影响',
        type: 'line',
        stack: 'total',
        areaStyle: {},
        data: steps.map(s => s.affected_stations),
        itemStyle: { color: '#e6a23c' }
      },
      {
        name: '正常',
        type: 'line',
        stack: 'total',
        areaStyle: {},
        data: steps.map(s => s.normal_stations),
        itemStyle: { color: '#67c23a' }
      }
    ]
  })
}

function togglePlayback() {
  isPlaying.value = !isPlaying.value

  if (isPlaying.value) {
    playbackTimer = setInterval(() => {
      if (currentStep.value < maxStep.value) {
        currentStep.value++
        updateGraphByStep(currentStep.value)
      } else {
        isPlaying.value = false
        clearInterval(playbackTimer)
      }
    }, 1000)
  } else {
    clearInterval(playbackTimer)
  }
}

watch(currentStep, (step) => {
  updateGraphByStep(step)
})

onMounted(() => {
  metroStore.fetchScenarios()

  window.addEventListener('resize', () => {
    if (graph && simulationG6Container.value) {
      graph.changeSize(
        simulationG6Container.value.clientWidth,
        simulationG6Container.value.clientHeight
      )
    }
  })
})
</script>

<style scoped>
.mt-20 { margin-top: 20px; }

.empty-state {
  margin-top: 60px;
}

.justify-between {
  justify-content: space-between;
}
</style>
