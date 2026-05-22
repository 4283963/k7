<template>
  <div class="data-management">
    <el-row :gutter="20">
      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Upload /></el-icon>
            加载地铁网络拓扑
          </div>
          <el-alert
            title="请上传站点和边的CSV文件"
            type="info"
            :closable="false"
            class="mb-20"
          />
          <el-form label-width="100px">
            <el-form-item label="站点文件">
              <el-upload
                ref="stationsUpload"
                :auto-upload="false"
                :on-change="handleStationsFileChange"
                accept=".csv"
              >
                <el-button>
                  <el-icon><Upload /></el-icon>
                  选择站点文件
                </el-button>
                <template #tip>
                  <div class="el-upload__tip">CSV格式，包含station_id, station_name, line_id等字段</div>
                </template>
              </el-upload>
              <div v-if="stationsFile" class="file-name">{{ stationsFile?.name }}</div>
            </el-form-item>
            <el-form-item label="边文件">
              <el-upload
                ref="edgesUpload"
                :auto-upload="false"
                :on-change="handleEdgesFileChange"
                accept=".csv"
              >
                <el-button>
                  <el-icon><Upload /></el-icon>
                  选择边文件
                </el-button>
                <template #tip>
                  <div class="el-upload__tip">CSV格式，包含from_station, to_station, line_id等字段</div>
                </template>
              </el-upload>
              <div v-if="edgesFile" class="file-name">{{ edgesFile?.name }}</div>
            </el-form-item>
            <el-form-item>
              <el-button
                type="primary"
                @click="loadTopology"
                :loading="metroStore.isLoading"
                :disabled="!stationsFile || !edgesFile"
              >
                加载拓扑
              </el-button>
            </el-form-item>
          </el-form>
        </div>
      </el-col>

      <el-col :span="12">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Upload /></el-icon>
            上传AFC刷卡数据
          </div>
          <el-alert
            title="支持CSV、Excel、Parquet格式"
            type="info"
            :closable="false"
            class="mb-20"
          />
          <el-form label-width="100px">
            <el-form-item label="AFC数据文件">
              <el-upload
                ref="afcUpload"
                :auto-upload="false"
                :on-change="handleAfcFileChange"
                accept=".csv,.xlsx,.xls,.parquet"
              >
                <el-button>
                  <el-icon><Upload /></el-icon>
                  选择AFC数据文件
                </el-button>
                <template #tip>
                  <div class="el-upload__tip">包含card_id, station_id, transaction_type, transaction_time等字段</div>
                </template>
              </el-upload>
              <div v-if="afcFile" class="file-name">{{ afcFile?.name }}</div>
            </el-form-item>
            <el-form-item label="是否高峰时段">
              <el-switch v-model="isPeak" />
            </el-form-item>
            <el-form-item>
              <el-button
                type="primary"
                @click="uploadAFCData"
                :loading="isUploading"
                :disabled="!afcFile"
              >
                上传并处理
              </el-button>
            </el-form-item>
          </el-form>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-20">
      <el-col :span="24">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Files /></el-icon>
            处理结果
          </div>
          <div v-if="uploadResult">
            <el-descriptions :column="3" border size="small">
              <el-descriptions-item label="原始记录数">
                {{ uploadResult.original_record_count }}
              </el-descriptions-item>
              <el-descriptions-item label="清洗后记录数">
                {{ uploadResult.cleaned_record_count }}
              </el-descriptions-item>
              <el-descriptions-item label="输出路径">
                {{ uploadResult.output_path }}
              </el-descriptions-item>
            </el-descriptions>
          </div>
          <el-empty v-else description="暂无处理结果" />
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-20">
      <el-col :span="24">
        <div class="card">
          <div class="card-title">
            <el-icon size="16" color="#409eff"><Download /></el-icon>
            示例数据下载
          </div>
          <el-row :gutter="20">
            <el-col :span="8">
              <el-card shadow="hover">
                <template #header>
                  <div class="card-header-text">站点示例数据</div>
                </template>
                <p>包含示例站点数据CSV文件</p>
                <el-button type="primary" size="small" @click="downloadSample('stations')">下载</el-button>
              </el-card>
            </el-col>
            <el-col :span="8">
              <el-card shadow="hover">
                <template #header>
                  <div class="card-header-text">边示例数据</div>
                </template>
                <p>包含示例边数据CSV文件</p>
                <el-button type="primary" size="small" @click="downloadSample('edges')">下载</el-button>
              </el-card>
            </el-col>
            <el-col :span="8">
              <el-card shadow="hover">
                <template #header>
                  <div class="card-header-text">AFC示例数据</div>
                </template>
                <p>包含示例AFC刷卡数据CSV文件</p>
                <el-button type="primary" size="small" @click="downloadSample('afc')">下载</el-button>
              </el-card>
            </el-col>
          </el-row>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useMetroStore } from '@/stores/metro'
import { metroApi } from '@/api/metro'
import { Upload, Files, Download } from '@element-plus/icons-vue'

const metroStore = useMetroStore()

const stationsFile = ref<File | null>(null)
const edgesFile = ref<File | null>(null)
const afcFile = ref<File | null>(null)
const isPeak = ref(false)
const isUploading = ref(false)
const uploadResult = ref<any>(null)

function handleStationsFileChange(file: any) {
  stationsFile.value = file.raw
}

function handleEdgesFileChange(file: any) {
  edgesFile.value = file.raw
}

function handleAfcFileChange(file: any) {
  afcFile.value = file.raw
}

async function loadTopology() {
  if (!stationsFile.value || !edgesFile.value) {
    ElMessage.warning('请先选择站点文件和边文件')
    return
  }

  try {
    const response = await metroStore.loadTopology(stationsFile.value, edgesFile.value)
    if (response.success) {
      ElMessage.success('网络拓扑加载成功')
      stationsFile.value = null
      edgesFile.value = null
    }
  } catch (error) {
    ElMessage.error('网络拓扑加载失败')
  }
}

async function uploadAFCData() {
  if (!afcFile.value) {
    ElMessage.warning('请先选择AFC数据文件')
    return
  }

  isUploading.value = true
  try {
    const response = await metroApi.uploadAFCData(afcFile.value)
    uploadResult.value = response
    ElMessage.success('AFC数据处理成功')
    afcFile.value = null
  } catch (error) {
    ElMessage.error('AFC数据处理失败')
  } finally {
    isUploading.value = false
  }
}

function downloadSample(type: string) {
  const sampleData: Record<string, string> = {
    stations: `station_id,station_name,line_id,line_name,is_transfer,transfer_lines,design_capacity,latitude,longitude
S001,站点A,1号线,1号线,false,,1000,39.9042,116.4074
S002,站点B,1号线,1号线,true,2号线,1500,39.9142,116.4174
S003,站点C,1号线,1号线,false,,1000,39.9242,116.4274
S004,站点D,2号线,2号线,true,1号线,1500,39.9042,116.4374
S005,站点E,2号线,2号线,false,,1000,39.8942,116.4474`,
    edges: `from_station,to_station,line_id,line_name,travel_time,distance,capacity
S001,S002,1号线,1号线,2,1.2,20000
S002,S003,1号线,1号线,2,1.1,20000
S004,S002,2号线,2号线,3,1.5,20000
S004,S005,2号线,2号线,2,1.0,20000`,
    afc: `card_id,station_id,station_name,line_id,line_name,transaction_type,transaction_time,amount,device_id
C00001,S001,站点A,1号线,1号线,entry,2024-01-15 08:00:00,3.0,D001
C00002,S001,站点A,1号线,1号线,exit,2024-01-15 08:30:00,3.0,D002
C00001,S003,站点C,1号线,1号线,exit,2024-01-15 09:00:00,3.0,D003
C00003,S004,站点D,2号线,2号线,entry,2024-01-15 08:15:00,3.0,D004`
  }

  const content = sampleData[type]
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
  const link = document.createElement('a')
  const url = URL.createObjectURL(blob)
  link.setAttribute('href', url)
  link.setAttribute('download', `${type}_sample.csv')
  link.style.visibility = 'hidden'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}
</script>

<style scoped>
.mb-20 { margin-bottom: 20px; }

.mt-20 { margin-top: 20px; }

.file-name {
  margin-top: 10px;
  color: #409eff;
  font-size: 12px;
}

.card-header-text {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
