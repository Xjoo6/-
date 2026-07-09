<template>
  <div class="page">
    <div v-if="!currentPeriod" class="panel">
      <div class="section-head">
        <div>
          <h2>异常汇总</h2>
          <p class="muted">默认按每次巡检任务汇总；异常总数为 0 表示已提交记录但未发现异常。</p>
        </div>
        <el-button @click="loadPeriods">刷新</el-button>
      </div>

      <el-table :data="periods" border stripe>
        <el-table-column prop="task_name" label="巡检任务" min-width="220" />
        <el-table-column prop="submitted_count" label="提交记录" width="100" />
        <el-table-column prop="total" label="异常总数" width="100" />
        <el-table-column label="待处理" width="90">
          <template #default="{ row }"><el-tag type="danger">{{ row.pending }}</el-tag></template>
        </el-table-column>
        <el-table-column label="处理中" width="90">
          <template #default="{ row }"><el-tag type="warning">{{ row.processing }}</el-tag></template>
        </el-table-column>
        <el-table-column label="已处理" width="90">
          <template #default="{ row }"><el-tag type="success">{{ row.done }}</el-tag></template>
        </el-table-column>
        <el-table-column label="已关闭" width="90">
          <template #default="{ row }"><el-tag type="info">{{ row.closed }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="latest_abnormal_at" label="最新异常时间" width="180" />
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openPeriod(row)">查看内容</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-else>
      <div class="toolbar">
        <div class="toolbar-left">
          <el-button @click="backToPeriods">返回期次</el-button>
          <strong>{{ currentPeriod.task_name }}</strong>
          <el-tag type="danger">异常 {{ currentPeriod.total }}</el-tag>
        </div>
        <div class="toolbar-right">
          <el-button @click="download">导出当前筛选</el-button>
        </div>
      </div>

      <div class="panel filter-panel">
        <div class="filter-grid">
          <el-input v-model="query.keyword" clearable placeholder="搜索异常项目/说明/备注" @keyup.enter="searchRecords" />
          <el-select v-model="query.process_status" clearable placeholder="处理状态" @change="searchRecords">
            <el-option label="待处理" value="pending" />
            <el-option label="处理中" value="processing" />
            <el-option label="已处理" value="done" />
            <el-option label="已关闭" value="closed" />
          </el-select>
          <el-select v-model="query.check_item_name" clearable filterable placeholder="异常项目" @change="searchRecords">
            <el-option v-for="item in checkItemOptions" :key="item" :label="item" :value="item" />
          </el-select>
          <el-select v-model="query.location_id" clearable filterable placeholder="地点" @change="searchRecords">
            <el-option v-for="item in locationOptions" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
          <el-select v-model="query.person_id" clearable filterable placeholder="巡检人员" @change="searchRecords">
            <el-option v-for="item in personOptions" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
          <div class="filter-actions">
            <el-button type="primary" @click="searchRecords">筛选</el-button>
            <el-button @click="resetQuery">重置</el-button>
          </div>
        </div>
      </div>

      <div class="panel">
        <el-table :data="rows" border stripe empty-text="当前筛选下没有异常记录">
          <el-table-column prop="location_name" label="地点" min-width="100" />
          <el-table-column prop="check_item_name" label="异常项目" min-width="150" />
          <el-table-column prop="person_name" label="巡检人员" width="110" />
          <el-table-column prop="abnormal_desc" label="异常说明" min-width="190" />
          <el-table-column label="图片" width="90">
            <template #default="{ row }">
              <el-link v-if="row.image_url" type="primary" :href="row.image_url" target="_blank">查看</el-link>
              <span v-else class="muted">无</span>
            </template>
          </el-table-column>
          <el-table-column label="处理状态" width="110">
            <template #default="{ row }">
              <el-tag :type="statusType(row.process_status)">{{ statusText(row.process_status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="remark" label="处理备注" min-width="180" />
          <el-table-column prop="created_at" label="提交时间" width="180" />
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEdit(row)">处理</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination
          v-model:current-page="query.page"
          v-model:page-size="query.page_size"
          layout="total, prev, pager, next"
          :total="total"
          style="margin-top: 14px"
          @current-change="loadRecords"
        />
      </div>
    </div>

    <el-dialog v-model="editVisible" title="处理异常记录" width="560px">
      <el-descriptions v-if="current" :column="1" border>
        <el-descriptions-item label="巡检任务">{{ current.task_name || currentPeriod?.task_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="地点">{{ current.location_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="异常项目">{{ current.check_item_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="异常说明">{{ current.abnormal_desc || '-' }}</el-descriptions-item>
        <el-descriptions-item label="巡检人员">{{ current.person_name || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-form label-position="top" style="margin-top: 14px">
        <el-form-item label="处理状态">
          <el-select v-model="editForm.process_status" style="width: 100%">
            <el-option label="待处理" value="pending" />
            <el-option label="处理中" value="processing" />
            <el-option label="已处理" value="done" />
            <el-option label="已关闭" value="closed" />
          </el-select>
        </el-form-item>
        <el-form-item label="处理备注">
          <el-input v-model="editForm.remark" type="textarea" :rows="4" placeholder="填写处理过程、维修结果或关闭原因" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存处理结果</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../../api'
import { downloadFile } from '../../utils/download'

const periods = ref([])
const currentPeriod = ref(null)
const rows = ref([])
const optionRows = ref([])
const total = ref(0)
const editVisible = ref(false)
const current = ref(null)
const query = reactive({
  page: 1,
  page_size: 20,
  keyword: '',
  process_status: '',
  check_item_name: '',
  location_id: '',
  person_id: ''
})
const editForm = reactive({ process_status: 'pending', remark: '' })

const checkItemOptions = computed(() =>
  uniqueOptions(optionRows.value.map((item) => item.check_item_name).filter(Boolean))
)
const locationOptions = computed(() =>
  uniqueEntityOptions(optionRows.value, 'location_id', 'location_name')
)
const personOptions = computed(() =>
  uniqueEntityOptions(optionRows.value, 'person_id', 'person_name')
)

async function loadPeriods() {
  periods.value = await api.listAbnormalPeriods()
}

async function openPeriod(row) {
  currentPeriod.value = row
  resetQuery(false)
  await loadOptionRows()
  await loadRecords()
}

function backToPeriods() {
  currentPeriod.value = null
  rows.value = []
  optionRows.value = []
  total.value = 0
  loadPeriods()
}

function baseParams() {
  if (!currentPeriod.value) return {}
  if (currentPeriod.value.inspection_task_id) {
    return { inspection_task_id: currentPeriod.value.inspection_task_id }
  }
  return { unlinked: 1 }
}

function cleanParams(params) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== '' && value !== null && value !== undefined)
  )
}

async function loadRecords() {
  const data = await api.listAbnormalRecords(cleanParams({ ...baseParams(), ...query }))
  rows.value = data.items || []
  total.value = data.total || 0
}

async function loadOptionRows() {
  const data = await api.listAbnormalRecords(cleanParams({ ...baseParams(), page: 1, page_size: 10000 }))
  optionRows.value = data.items || []
}

function searchRecords() {
  query.page = 1
  loadRecords()
}

function resetQuery(shouldLoad = true) {
  query.keyword = ''
  query.process_status = ''
  query.check_item_name = ''
  query.location_id = ''
  query.person_id = ''
  query.page = 1
  if (shouldLoad) loadRecords()
}

function openEdit(row) {
  current.value = row
  editForm.process_status = row.process_status || 'pending'
  editForm.remark = row.remark || ''
  editVisible.value = true
}

async function saveEdit() {
  await api.updateAbnormalRecord(current.value.id, editForm)
  ElMessage.success('处理结果已保存')
  editVisible.value = false
  await Promise.all([loadRecords(), loadOptionRows(), loadPeriods()])
  if (currentPeriod.value) {
    const latest = periods.value.find((item) =>
      item.inspection_task_id === currentPeriod.value.inspection_task_id
    )
    if (latest) currentPeriod.value = latest
  }
}

function statusText(status) {
  const map = {
    pending: '待处理',
    processing: '处理中',
    done: '已处理',
    closed: '已关闭'
  }
  return map[status] || status || '-'
}

function statusType(status) {
  const map = {
    pending: 'danger',
    processing: 'warning',
    done: 'success',
    closed: 'info'
  }
  return map[status] || 'info'
}

function uniqueOptions(values) {
  return [...new Set(values)].sort()
}

function uniqueEntityOptions(items, idKey, nameKey) {
  const map = new Map()
  items.forEach((item) => {
    if (!item[idKey]) return
    map.set(item[idKey], { id: item[idKey], name: item[nameKey] || `${item[idKey]}` })
  })
  return Array.from(map.values()).sort((a, b) => String(a.name).localeCompare(String(b.name)))
}

function download() {
  const params = new URLSearchParams(cleanParams({ ...baseParams(), ...query }))
  params.delete('page')
  params.delete('page_size')
  const suffix = params.toString()
  downloadFile(`/api/abnormal-records/export${suffix ? `?${suffix}` : ''}`, 'abnormal_records.xlsx')
}

onMounted(loadPeriods)
</script>

<style scoped>
.section-head {
  align-items: center;
  display: flex;
  gap: 12px;
  justify-content: space-between;
  margin-bottom: 14px;
}

.section-head h2,
.section-head p {
  margin: 0;
}

.filter-panel {
  margin-bottom: 14px;
}

.filter-grid {
  display: grid;
  gap: 10px;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
}

.filter-actions {
  display: flex;
  gap: 10px;
}

.muted {
  color: #94a3b8;
}

@media (max-width: 760px) {
  .section-head,
  .toolbar,
  .toolbar-left,
  .toolbar-right,
  .filter-actions {
    align-items: stretch;
    flex-direction: column;
  }
}
</style>
