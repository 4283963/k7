<template>
  <div class="topology">
    <div class="card">
      <div class="card-header mb-20">
        <div class="header-row">
          <h3 class="card-title">
            <el-icon size="18" color="#409eff"><Warning /></el-icon>
            突发故障模拟器 (What-If)
          </h3>
          <div class="header-actions">
            <el-tag v-if="whatIfActive" type="danger" effect="dark">
              What-If 模式: {{ selectedHorizon }}分钟后
            </el-tag>
            <el-tag v-else type="success">
              正常视图
            </el-tag>
          </div>
        </div>

        <div class="whatif-controls">
          <div class="control-group">
            <label class="control-label">
              <el-icon><Clock /></el-icon>
              时间戳
            </label>
            <el-time-picker
              v-model="selectedTime"
              format="HH:mm"
              value-format="HH:mm"
              placeholder="选择时间"
              style="width: 140px"
              @change="onTimeChange"
            />
          </div>

          <div class="control-group">
            <label class="control-label">
              <el-icon><VideoPlay /></el-icon>
              故障站点
            </label>
            <el-select
              v-model="failedStations"
              multiple
              collapse-tags
              collapse-tags-tooltip
              placeholder="选择故障站点"
              style="width: 250px"
              @change="onFailedStationsChange"
            >
              <el-option
                v-for="station in metroStore.stations"
                :key="station.id"
                :label="station.name"
                :value="station.id"
              >
                <span>{{ station.name }}</span>
                <el-tag v-if="station.is_transfer" type="danger" size="small" style="margin-left: 8px">
                  换乘
                </el-tag>
              </el-option>
            </el-select>
          </div>

          <div class="control-group">
            <label class="control-label">
              <el-icon><Timer /></el-icon>
              预测时间点
            </label>
            <div class="horizon-buttons">
              <el-button
                v-for="h in predictionHorizons"
                :key="h"
                :type="selectedHorizon === h ? 'primary' : 'default'"
                size="small"
                @click="selectHorizon(h)"
              >
                {{ h }}分钟
              </el-button>
            </div>
          </div>

          <div class="control-group">
            <el-button
              type="primary"
              :loading="predicting"
              :disabled="failedStations.length === 0"
              @click="runWhatIfPrediction"
            >
              <el-icon><VideoPlay /></el-icon>
              运行预测
            </el-button>
            <el-button
              v-if="whatIfActive"
              @click="resetWhatIf"
            >
              <el-icon><RefreshLeft /></el-icon>
              重置
            </el-button>
          </div>
        </div>

        <div class="timeline-slider">
          <el-slider
            v-model="timeSliderValue"
            :min="0"
            :max="23"
            :step="0.5"
            :marks="timeMarks"
            show-stops
            show-tooltip
            format-tooltip="formatTimeTooltip"
            @change="onSliderChange"
          />
          <div class="timeline-labels">
            <span>00:00</span>
            <span>早高峰</span>
            <span>午间</span>
            <span>晚高峰</span>
            <span>深夜</span>
          </div>
        </div>
      </div>

      <div class="prediction-summary" v-if="predictionResult">
        <el-descriptions :column="5" border size="small">
          <el-descriptions-item label="时间点">
            {{ predictionResult.summary.timestamp }}
          </el-descriptions-item>
          <el-descriptions-item label="时段类型">
            <el-tag :type="getPeriodType(predictionResult.summary.period)">
              {{ getPeriodLabel(predictionResult.summary.period) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="故障站点">
            {{ predictionResult.summary.failed_stations.length }} 个
          </el-descriptions-item>
          <el-descriptions-item label="预测范围">
            {{ predictionResult.summary.prediction_horizons.join(' / ') }} 分钟
          </el-descriptions-item>
          <el-descriptions-item label="当前预测">
            <el-tag type="danger">{{ selectedHorizon }} 分钟后</el-tag>
          </el-descriptions-item>
        </el-descriptions>
      </div>

      <div class="g6-container" ref="g6Container">
        <div class="performance-stats" v-if="showStats">
          <div>时间: {{ selectedTime }}</div>
          <div v-if="whatIfActive">故障: {{ failedStations.length }}站</div>
          <div>缩放: {{ currentZoom.toFixed(2) }}x</div>
        </div>

        <div class="status-legend" v-if="whatIfActive">
          <div class="legend-item"><span class="dot failed"></span>故障</div>
          <div class="legend-item"><span class="dot congested"></span>拥堵</div>
          <div class="legend-item"><span class="dot affected"></span>受影响</div>
          <div class="legend-item"><span class="dot normal"></span>正常</div>
        </div>
      </div>
    </div>

    <el-row :gutter="20" class="mt-20">
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><InfoFilled /></el-icon>
            站点详情
          </div>
          <el-descriptions
            v-if="selectedStation"
            :column="2"
            border
            size="small"
          >
            <el-descriptions-item label="站点ID">
              {{ selectedStation.id }}
            </el-descriptions-item>
            <el-descriptions-item label="站点名称">
              {{ selectedStation.name }}
            </el-descriptions-item>
            <el-descriptions-item label="所属线路">
              {{ selectedStation.line_name }}
            </el-descriptions-item>
            <el-descriptions-item label="是否换乘站">
              <el-tag :type="selectedStation.is_transfer ? 'danger' : 'success'">
                {{ selectedStation.is_transfer ? '是' : '否' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="设计容量">
              {{ selectedStation.design_capacity }} 人/小时
            </el-descriptions-item>
            <el-descriptions-item label="当前状态" v-if="whatIfActive">
              <el-tag :type="getStatusType(currentStationStatus?.status)">
                {{ getStatusLabel(currentStationStatus?.status) }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="拥堵指数" v-if="whatIfActive">
              {{ (currentStationStatus?.congestion_level || 0).toFixed(3) }}
            </el-descriptions-item>
          </el-descriptions>
          <el-empty v-else description="点击节点查看站点详情" />
        </div>
      </el-col>
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Legend /></el-icon>
            图例说明
          </div>
          <div class="legend-list">
            <div class="legend-item">
              <div class="legend-dot transfer"></div>
              <span>换乘站</span>
            </div>
            <div class="legend-item">
              <div class="legend-dot normal"></div>
              <span>普通站</span>
            </div>
            <div class="legend-item">
              <div class="legend-line line1"></div>
              <span>线路连接</span>
            </div>
          </div>
          <div class="prediction-legend" v-if="whatIfActive">
            <el-divider content-position="left">故障状态</el-divider>
            <div class="legend-list">
              <div class="legend-item">
                <div class="legend-dot" style="background: #f56c6c; width: 24px; height: 24px;"></div>
                <span>故障站点 (拥堵值: 1.0)</span>
              </div>
              <div class="legend-item">
                <div class="legend-dot" style="background: #e6a23c; width: 20px; height: 20px;"></div>
                <span>拥堵站点 (0.6-0.9)</span>
              </div>
              <div class="legend-item">
                <div class="legend-dot" style="background: #f0c78a; width: 16px; height: 16px;"></div>
                <span>受影响站点 (0.1-0.6)</span>
              </div>
              <div class="legend-item">
                <div class="legend-dot" style="background: #67c23a; width: 12px; height: 12px;"></div>
                <span>正常站点 (<0.1)</span>
              </div>
            </div>
          </div>
        </div>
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
import { ref, computed, onMounted, watch, nextTick, onUnmounted } from 'vue'
import G6 from '@antv/g6'
import { ElMessage } from 'element-plus'
import { useMetroStore } from '@/stores/metro'
import type { Station } from '@/stores/metro'
import { metroApi, type WhatIfPredictionResponse, type StationPrediction } from '@/api/metro'
import {
  Clock, Warning, VideoPlay, Timer, RefreshLeft,
  InfoFilled, Legend
} from '@element-plus/icons-vue'

const metroStore = useMetroStore()

const g6Container = ref<HTMLElement>()
const selectedStation = ref<Station | null>(null)
const isForceLayout = ref(true)
const lodEnabled = ref(true)
const showStats = ref(true)
const currentZoom = ref(1)

const selectedTime = ref('08:30')
const failedStations = ref<string[]>([])
const selectedHorizon = ref(5)
const predictionHorizons = [5, 15, 30]
const timeSliderValue = ref(8.5)
const whatIfActive = ref(false)
const predicting = ref(false)
const predictionResult = ref<WhatIfPredictionResponse | null>(null)
const currentPredictions = ref<Record<string, StationPrediction>>({})

let graph: any = null
let animationFrameId: number | null = null

const timeMarks: Record<number, string> = {
  0: '0',
  6: '6',
  8: '早高峰',
  12: '午间',
  18: '晚高峰',
  23: '24'
}

const lineColors: Record<string, string> = {
  '1号线': '#e53935',
  '2号线': '#1e88e5',
  '3号线': '#43a047',
  '4号线': '#ff9800',
  '5号线': '#9c27b0',
  '6号线': '#00bcd4',
  '7号线': '#f44336',
  '8号线': '#795548',
  '9号线': '#607d8b',
  '10号线': '#ffc107'
}

function getLineColor(lineId: string): string {
  return lineColors[lineId] || `hsl(${Math.random() * 360}, 70%, 50%)`
}

function formatTimeTooltip(val: number): string {
  const hours = Math.floor(val)
  const minutes = Math.round((val - hours) * 60)
  return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}`
}

function onSliderChange(val: number) {
  selectedTime.value = formatTimeTooltip(val)
}

function onTimeChange(time: string) {
  if (time) {
    const [h, m] = time.split(':').map(Number)
    timeSliderValue.value = h + m / 60
  }
}

function onFailedStationsChange() {
  if (whatIfActive.value) {
    runWhatIfPrediction()
  }
}

function selectHorizon(h: number) {
  selectedHorizon.value = h
  updateGraphWithPredictions()
}

function getStatusType(status?: string): string {
  switch (status) {
    case 'failed': return 'danger'
    case 'congested': return 'warning'
    case 'affected': return 'info'
    default: return 'success'
  }
}

function getStatusLabel(status?: string): string {
  switch (status) {
    case 'failed': return '故障'
    case 'congested': return '拥堵'
    case 'affected': return '受影响'
    default: return '正常'
  }
}

function getPeriodType(period: string): string {
  switch (period) {
    case 'peak': return 'danger'
    case 'lunch': return 'warning'
    case 'night': return 'info'
    default: return ''
  }
}

function getPeriodLabel(period: string): string {
  switch (period) {
    case 'peak': return '高峰时段'
    case 'lunch': return '午间时段'
    case 'night': return '夜间低峰'
    default: return '平峰时段'
  }
}

const currentStationStatus = computed(() => {
  if (!selectedStation.value) return null
  return currentPredictions.value[selectedStation.value.id]
})

function getStatusColor(status: string): string {
  switch (status) {
    case 'failed': return '#f56c6c'
    case 'congested': return '#e6a23c'
    case 'affected': return '#f0c78a'
    default: return '#67c23a'
  }
}

function getNodeSize(status: string, isTransfer: boolean): number {
  const baseSize = isTransfer ? 20 : 12
  switch (status) {
    case 'failed': return baseSize * 1.8
    case 'congested': return baseSize * 1.4
    case 'affected': return baseSize * 1.1
    default: return baseSize
  }
}

function getEdgeWidth(status: string): number {
  switch (status) {
    case 'failed': return 4
    case 'congested': return 3
    case 'affected': return 2
    default: return 1.5
  }
}

async function runWhatIfPrediction() {
  if (failedStations.value.length === 0) {
    ElMessage.warning('请至少选择一个故障站点')
    return
  }

  predicting.value = true

  try {
    const result = await metroApi.whatIfPredict({
      timestamp: selectedTime.value,
      failed_stations: failedStations.value,
      prediction_horizons: predictionHorizons
    })

    predictionResult.value = result
    whatIfActive.value = true
    updateGraphWithPredictions()

    ElMessage.success(`预测完成: ${selectedTime.value} 故障，${selectedHorizon.value}分钟后影响 ${result.predictions[selectedHorizon.value]?.length || 0} 个站点`)
  } catch (error) {
    console.error('What-If 预测失败:', error)
    ElMessage.error('预测失败，请重试')
  } finally {
    predicting.value = false
  }
}

function resetWhatIf() {
  whatIfActive.value = false
  predictionResult.value = null
  currentPredictions.value = {}
  updateGraphWithPredictions()
  ElMessage.info('已重置为正常视图')
}

function updateGraphWithPredictions() {
  if (!graph) return

  let predictions: StationPrediction[] = []
  if (whatIfActive.value && predictionResult.value) {
    predictions = predictionResult.value.predictions[selectedHorizon.value] || []
  }

  const predictionMap: Record<string, StationPrediction> = {}
  predictions.forEach(p => {
    predictionMap[p.station_id] = p
  })
  currentPredictions.value = predictionMap

  const nodes = graph.getNodes()
  nodes.forEach((node: any) => {
    const model = node.getModel()
    const isTransfer = model.isTransfer
    const prediction = predictionMap[model.id]

    if (prediction && whatIfActive.value) {
      const color = getStatusColor(prediction.status)
      const size = getNodeSize(prediction.status, isTransfer)

      graph.updateItem(node, {
        style: {
          fill: color,
          stroke: prediction.status === 'failed' ? '#ff0000' : '#fff',
          lineWidth: prediction.status === 'failed' ? 3 : 2
        },
        size,
        labelCfg: {
          style: {
            fontSize: 10,
            opacity: 1
          }
        }
      })
    } else {
      graph.updateItem(node, {
        style: {
          fill: isTransfer ? '#f56c6c' : '#67c23a',
          stroke: '#fff',
          lineWidth: 2
        },
        size: isTransfer ? 20 : 12,
        labelCfg: {
          style: {
            fontSize: 10,
            opacity: 1
          }
        }
      })
    }
  })

  const edges = graph.getEdges()
  edges.forEach((edge: any) => {
    const source = edge.getSource()
    const target = edge.getTarget()
    const sourcePrediction = predictionMap[source.getID()]
    const targetPrediction = predictionMap[target.getID()]

    if (whatIfActive.value && (sourcePrediction || targetPrediction)) {
      const worstStatus = getWorstStatus(
        sourcePrediction?.status || 'normal',
        targetPrediction?.status || 'normal'
      )
      const width = getEdgeWidth(worstStatus)
      const color = getStatusColor(worstStatus)

      graph.updateItem(edge, {
        style: {
          stroke: color,
          lineWidth: width,
          opacity: 0.8
        }
      })
    } else {
      graph.updateItem(edge, {
        style: {
          stroke: '#999',
          lineWidth: 2,
          opacity: 0.6
        }
      })
    }
  })

  graph.paint()
}

function getWorstStatus(s1: string, s2: string): string {
  const priority = ['failed', 'congested', 'affected', 'normal']
  const idx1 = priority.indexOf(s1)
  const idx2 = priority.indexOf(s2)
  return priority[Math.min(idx1, idx2)]
}

function initGraph() {
  if (!g6Container.value || !metroStore.isGraphLoaded) return

  if (graph) {
    graph.destroy()
    graph = null
  }

  const width = g6Container.value.clientWidth
  const height = g6Container.value.clientHeight

  const nodes = metroStore.stations.map(station => ({
    id: station.id,
    label: station.name,
    x: station.longitude ? (station.longitude - 116) * 1000 : undefined,
    y: station.latitude ? (40 - station.latitude) * 1000 : undefined,
    isTransfer: station.is_transfer,
    lineId: station.line_id,
    lineName: station.line_name,
    size: station.is_transfer ? 20 : 12,
    color: station.is_transfer ? '#f56c6c' : '#67c23a',
    importance: station.is_transfer ? 10 : 1
  }))

  const edges = metroStore.edges.map(edge => ({
    source: edge.source,
    target: edge.target,
    lineId: edge.line_id,
    color: getLineColor(edge.line_id),
    size: 2
  }))

  const layout = isForceLayout.value
    ? {
        type: 'force',
        preventOverlap: true,
        nodeSize: 20,
        linkDistance: 80,
        nodeStrength: -300,
        edgeStrength: 0.1,
        workerEnabled: true
      }
    : {
        type: 'circular',
        radius: 300,
        sortBy: 'lineId'
      }

  graph = new G6.Graph({
    container: g6Container.value,
    width,
    height,
    layout,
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
        },
        'drag-node',
        'click-select'
      ]
    },
    nodeStateStyles: {
      selected: {
        lineWidth: 4,
        stroke: '#409eff'
      },
      hover: {
        lineWidth: 3,
        stroke: '#ff9800'
      }
    }
  })

  graph.data({ nodes, edges })
  graph.render()

  graph.on('node:click', (evt: any) => {
    const nodeId = evt.item.getID()
    selectedStation.value = metroStore.getStationById(nodeId) || null
  })

  graph.on('canvas:click', () => {
    selectedStation.value = null
  })

  graph.on('viewportchange', (evt: any) => {
    if (evt.action === 'zoom' || evt.action === 'drag') {
      currentZoom.value = graph.getZoom()
    }
  })

  if (whatIfActive.value) {
    updateGraphWithPredictions()
  }
}

watch(
  () => metroStore.isGraphLoaded,
  (loaded) => {
    if (loaded) {
      nextTick(() => initGraph())
    }
  }
)

onMounted(() => {
  if (metroStore.isGraphLoaded) {
    nextTick(() => initGraph())
  }

  window.addEventListener('resize', () => {
    if (graph && g6Container.value) {
      graph.changeSize(g6Container.value.clientWidth, g6Container.value.clientHeight)
    }
  })
})

onUnmounted(() => {
  if (animationFrameId) {
    cancelAnimationFrame(animationFrameId)
  }
  if (graph) {
    graph.destroy()
    graph = null
  }
})
</script>

<style scoped>
.card-header {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.whatif-controls {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  align-items: flex-end;
  padding: 15px;
  background: #f5f7fa;
  border-radius: 6px;
}

.control-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.control-label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: #606266;
}

.horizon-buttons {
  display: flex;
  gap: 8px;
}

.timeline-slider {
  padding: 15px 20px;
  background: #fafafa;
  border-radius: 6px;
}

.timeline-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.prediction-summary {
  margin-bottom: 15px;
}

.g6-container {
  position: relative;
  width: 100%;
  height: 600px;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  overflow: hidden;
}

.performance-stats {
  position: absolute;
  top: 10px;
  right: 10px;
  background: rgba(0, 0, 0, 0.7);
  color: #fff;
  padding: 8px 12px;
  border-radius: 4px;
  font-size: 12px;
  font-family: monospace;
  z-index: 100;
  pointer-events: none;
}

.performance-stats div {
  margin: 2px 0;
}

.status-legend {
  position: absolute;
  top: 10px;
  left: 10px;
  background: rgba(255, 255, 255, 0.9);
  padding: 10px 15px;
  border-radius: 4px;
  display: flex;
  gap: 15px;
  z-index: 100;
}

.status-legend .legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}

.status-legend .dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

.status-legend .dot.failed { background: #f56c6c; }
.status-legend .dot.congested { background: #e6a23c; }
.status-legend .dot.affected { background: #f0c78a; }
.status-legend .dot.normal { background: #67c23a; }

.legend-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 10px;
}

.legend-dot {
  width: 16px;
  height: 16px;
  border-radius: 50%;
}

.legend-dot.transfer {
  background: #f56c6c;
}

.legend-dot.normal {
  background: #67c23a;
}

.legend-line {
  width: 30px;
  height: 3px;
  border-radius: 2px;
}

.legend-line.line1 {
  background: #999;
}

.prediction-legend {
  margin-top: 20px;
}

.mt-20 { margin-top: 20px; }

.empty-state {
  margin-top: 60px;
}

.mb-20 {
  margin-bottom: 20px;
}
</style>
