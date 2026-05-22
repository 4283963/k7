<template>
  <div class="dashboard">
    <el-row :gutter="20" class="mb-20">
      <el-col :span="6">
        <div class="stat-card">
          <div class="stat-icon blue">
            <el-icon size="28"><Location /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ metroStore.stationCount }}</div>
            <div class="stat-label">站点总数</div>
          </div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="stat-icon green">
            <el-icon size="28"><Connection /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ metroStore.edgeCount }}</div>
            <div class="stat-label">线路连接</div>
          </div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="stat-icon orange">
            <el-icon size="28"><Guide /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ metroStore.lineCount }}</div>
            <div class="stat-label">线路数量</div>
          </div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="stat-icon purple">
            <el-icon size="28"><SwitchButton /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ metroStore.transferCount }}</div>
            <div class="stat-label">换乘站点</div>
          </div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20">
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><TrendCharts /></el-icon>
            线路站点分布
          </div>
          <div ref="lineChartRef" class="chart-container"></div>
        </div>
      </el-col>
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><PieChart /></el-icon>
            换乘站比例
          </div>
          <div ref="transferChartRef" class="chart-container"></div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-20">
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><List /></el-icon>
            换乘站点列表
          </div>
          <el-table :data="transferStations" style="width: 100%" max-height="350">
            <el-table-column prop="name" label="站点名称" min-width="120" />
            <el-table-column prop="line_name" label="所属线路" width="120" />
            <el-table-column label="可换乘线路" min-width="200">
              <template #default="{ row }">
                <el-tag
                  v-for="line in getTransferLines(row.id)"
                  :key="line"
                  size="small"
                  style="margin-right: 5px"
                >
                  {{ line }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-col>
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><InfoFilled /></el-icon>
            系统状态
          </div>
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="后端服务">
              <el-tag :type="backendStatus ? 'success' : 'danger'">
                {{ backendStatus ? '运行中' : '未连接' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="网络拓扑">
              <el-tag :type="metroStore.isGraphLoaded ? 'success' : 'warning'">
                {{ metroStore.isGraphLoaded ? '已加载' : '未加载' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="故障场景">
              <span>{{ metroStore.scenarios.length }} 个已创建</span>
            </el-descriptions-item>
            <el-descriptions-item label="最近模拟">
              <span v-if="metroStore.currentSimulation">
                {{ metroStore.currentSimulation.scenario_id }}
              </span>
              <span v-else class="text-gray">无</span>
            </el-descriptions-item>
          </el-descriptions>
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
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { useMetroStore } from '@/stores/metro'
import { metroApi } from '@/api/metro'
import {
  Location,
  Connection,
  Guide,
  SwitchButton,
  TrendCharts,
  PieChart,
  List,
  InfoFilled
} from '@element-plus/icons-vue'

const metroStore = useMetroStore()

const lineChartRef = ref<HTMLElement>()
const transferChartRef = ref<HTMLElement>()
const backendStatus = ref(false)

const transferStations = computed(() => {
  return metroStore.stations.filter(s => s.is_transfer)
})

function getTransferLines(stationId: string): string[] {
  const station = metroStore.stations.find(s => s.id === stationId)
  if (!station) return []
  return [station.line_name]
}

async function checkBackendStatus() {
  try {
    await metroApi.healthCheck()
    backendStatus.value = true
  } catch {
    backendStatus.value = false
  }
}

function initLineChart() {
  if (!lineChartRef.value || metroStore.lines.length === 0) return

  const chart = echarts.init(lineChartRef.value)
  const lineData = Object.entries(metroStore.lines).map(([lineId, stations]) => ({
    name: lineId,
    value: stations.length
  }))

  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: {
      type: 'category',
      data: lineData.map(d => d.name),
      axisLabel: { rotate: 45 }
    },
    yAxis: { type: 'value', name: '站点数' },
    series: [{
      data: lineData.map(d => d.value),
      type: 'bar',
      itemStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#83bff6' },
          { offset: 0.5, color: '#188df0' },
          { offset: 1, color: '#188df0' }
        ])
      },
      label: { show: true, position: 'top' }
    }]
  })
}

function initTransferChart() {
  if (!transferChartRef.value) return

  const total = metroStore.stationCount
  const transferCount = metroStore.transferCount
  const normalCount = total - transferCount

  const chart = echarts.init(transferChartRef.value)
  chart.setOption({
    tooltip: { trigger: 'item' },
    legend: { bottom: '5%', left: 'center' },
    series: [{
      name: '站点类型',
      type: 'pie',
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 10, borderColor: '#fff', borderWidth: 2 },
      label: { show: true, formatter: '{b}: {c} ({d}%)' },
      data: [
        { value: transferCount, name: '换乘站', itemStyle: { color: '#f56c6c' } },
        { value: normalCount, name: '普通站', itemStyle: { color: '#67c23a' } }
      ]
    }]
  })
}

watch(
  () => metroStore.isGraphLoaded,
  (loaded) => {
    if (loaded) {
      nextTick(() => {
        initLineChart()
        initTransferChart()
      })
    }
  }
)

onMounted(() => {
  checkBackendStatus()
  if (metroStore.isGraphLoaded) {
    nextTick(() => {
      initLineChart()
      initTransferChart()
    })
  }
})
</script>

<style scoped>
.stat-card {
  background: #fff;
  border-radius: 8px;
  padding: 20px;
  display: flex;
  align-items: center;
  gap: 15px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
}

.stat-icon {
  width: 60px;
  height: 60px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
}

.stat-icon.blue { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
.stat-icon.green { background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); }
.stat-icon.orange { background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); }
.stat-icon.purple { background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); }

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #909399;
  margin-top: 5px;
}

.mt-20 { margin-top: 20px; }

.empty-state {
  margin-top: 60px;
}

.text-gray {
  color: #909399;
}
</style>
