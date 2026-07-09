<template>
  <div class="page">
    <div class="panel">
      <div class="section-head">
        <h2>我的巡检任务</h2>
        <el-button @click="load">刷新</el-button>
      </div>
      <el-table :data="taskRows" border stripe>
        <el-table-column prop="task_name" label="巡检任务" min-width="180" />
        <el-table-column label="任务状态" width="110">
          <template #default="{ row }">
            <el-tag :type="isTaskOpen(row) ? 'success' : 'info'">{{ isTaskOpen(row) ? '开启' : '关闭' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="完成情况" width="150">
          <template #default="{ row }">{{ row.submitted_count }} / {{ row.assignment_count }}</template>
        </el-table-column>
        <el-table-column prop="task_created_at" label="发布时间" width="170" />
        <el-table-column label="操作" width="130">
          <template #default="{ row }">
            <el-button link type="primary" @click="selectTask(row)">查看任务</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-if="currentTask" class="panel detail-panel">
      <div class="section-head">
        <div>
          <h2>{{ currentTask.task_name }}</h2>
          <p class="muted">当前任务包含 {{ selectedAssignments.length }} 个巡检地点。</p>
        </div>
        <el-tag :type="isTaskOpen(currentTask) ? 'success' : 'info'">
          {{ isTaskOpen(currentTask) ? '可记录 / 可修改' : '已关闭，仅可查看' }}
        </el-tag>
      </div>
      <el-table :data="selectedAssignments" border stripe>
        <el-table-column prop="location_name" label="巡检地点" min-width="160" />
        <el-table-column label="提交状态" width="110">
          <template #default="{ row }">
            <el-tag :type="row.status === 'submitted' ? 'success' : 'warning'">
              {{ row.status === 'submitted' ? '已提交' : '待提交' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="submitted_at" label="提交时间" width="170" />
        <el-table-column label="操作" width="160">
          <template #default="{ row }">
            <el-button link type="primary" @click="openSubmit(row)">
              {{ isTaskOpen(row) ? (row.status === 'submitted' ? '查看/修改' : '填写结果') : '查看记录' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="visible" :title="formTitle" width="860px">
      <el-alert
        v-if="!currentTaskOpen"
        title="该巡检任务已关闭，只能查看记录，不能修改。"
        type="info"
        show-icon
        :closable="false"
        class="closed-alert"
      />
      <el-table :data="checkRows" border stripe empty-text="当前巡检模板暂无检查项，可在下方填写特殊情况补充。">
        <el-table-column prop="item_name" label="检查项" min-width="180" />
        <el-table-column prop="item_type" label="类型" width="130" />
        <el-table-column label="结果" min-width="220">
          <template #default="{ row }">
            <el-select v-if="row.item_type === 'option'" v-model="row.result_value" :disabled="!currentTaskOpen" style="width: 100%">
              <el-option v-for="option in row.option_list" :key="option" :label="option" :value="option" />
            </el-select>
            <span v-else-if="row.item_type === 'image'" class="muted">请在右侧上传图片</span>
            <el-input v-else v-model="row.result_value" :disabled="!currentTaskOpen" />
          </template>
        </el-table-column>
        <el-table-column label="备注/异常说明" min-width="200">
          <template #default="{ row }">
            <el-input v-model="row.remark" :disabled="!currentTaskOpen" />
          </template>
        </el-table-column>
        <el-table-column label="现场照片" min-width="180">
          <template #default="{ row }">
            <el-upload
              :show-file-list="false"
              accept="image/*"
              :disabled="!currentTaskOpen"
              :http-request="(option) => uploadImage(option, row)"
            >
              <el-button size="small">上传图片</el-button>
            </el-upload>
            <el-link v-if="row.image_url" type="primary" :href="row.image_url" target="_blank">查看图片</el-link>
          </template>
        </el-table-column>
      </el-table>
      <div class="special-section">
        <div class="special-title">特殊情况补充</div>
        <el-input
          v-model="specialNote"
          :disabled="!currentTaskOpen"
          type="textarea"
          :rows="3"
          maxlength="500"
          show-word-limit
          placeholder="遇到模板检查项之外的问题，可以在这里说明"
        />
        <div class="special-upload">
          <el-upload
            :show-file-list="false"
            accept="image/*"
            :disabled="!currentTaskOpen"
            :http-request="uploadSpecialImage"
          >
            <el-button size="small">上传特殊情况图片</el-button>
          </el-upload>
          <el-link v-if="specialImageUrl" type="primary" :href="specialImageUrl" target="_blank">查看图片</el-link>
          <el-button v-if="specialImageUrl && currentTaskOpen" size="small" link type="danger" @click="specialImageUrl = ''">移除图片</el-button>
        </div>
      </div>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :disabled="!currentTaskOpen" @click="submit">提交巡检结果</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../../api'
import { useUserStore } from '../../store/user'

const userStore = useUserStore()
const rows = ref([])
const visible = ref(false)
const current = ref(null)
const currentTask = ref(null)
const checkRows = ref([])
const specialNote = ref('')
const specialImageUrl = ref('')
const formTitle = computed(() => current.value ? `${current.value.task_name} - ${current.value.location_name}` : '填写巡检结果')
const taskRows = computed(() => {
  const map = new Map()
  rows.value.forEach((row) => {
    const key = row.inspection_task_id
    if (!map.has(key)) {
      map.set(key, {
        inspection_task_id: key,
        task_name: row.task_name,
        task_status: row.task_status,
        task_created_at: row.task_created_at,
        assignment_count: 0,
        submitted_count: 0,
        assignments: []
      })
    }
    const task = map.get(key)
    task.assignment_count += 1
    if (row.status === 'submitted') task.submitted_count += 1
    task.assignments.push(row)
  })
  return Array.from(map.values())
})
const selectedAssignments = computed(() => currentTask.value?.assignments || [])
const currentTaskOpen = computed(() => current.value ? isTaskOpen(current.value) : true)

async function load() {
  rows.value = await api.myInspections()
  if (currentTask.value) {
    const latest = taskRows.value.find((item) => item.inspection_task_id === currentTask.value.inspection_task_id)
    currentTask.value = latest || null
  }
}

function selectTask(row) {
  currentTask.value = row
}

async function openSubmit(row) {
  current.value = row
  const data = await api.myInspectionForm(row.id)
  const existing = new Map((data.results || []).map((item) => [Number(item.check_item_id), item]))
  checkRows.value = data.check_items.map((item) => ({
    ...item,
    item_type: normalizeItemType(item.item_type),
    option_list: optionList(item),
    result_value: existing.get(Number(item.id))?.result_value || item.default_value || (isOptionType(item.item_type) ? optionList(item)[0] || '' : ''),
    remark: existing.get(Number(item.id))?.remark || '',
    image_url: existing.get(Number(item.id))?.image_url || ''
  }))
  current.value.task_status = data.task.status
  specialNote.value = data.assignment.special_note || ''
  specialImageUrl.value = data.assignment.special_image_url || ''
  visible.value = true
}

async function submit() {
  if (!currentTaskOpen.value) {
    ElMessage.warning('巡检任务已关闭，不能修改')
    return
  }
  const missing = checkRows.value.find((item) => item.required && !String(item.result_value ?? '').trim())
  if (missing) {
    ElMessage.warning(`请填写检查项：${missing.item_name}`)
    return
  }
  await api.submitInspectionResult(current.value.inspection_task_id, {
    person_id: userStore.user.person_id,
    location_id: current.value.location_id,
    special_note: specialNote.value,
    special_image_url: specialImageUrl.value,
    results: checkRows.value.map((item) => ({
      check_item_id: item.id,
      check_item_name: item.item_name,
      result_value: item.result_value,
      remark: item.remark,
      image_url: item.image_url
    }))
  })
  ElMessage.success('提交成功')
  visible.value = false
  await load()
}

async function uploadImage(option, row) {
  if (!currentTaskOpen.value) return
  const formData = new FormData()
  formData.append('file', option.file)
  const data = await api.uploadInspectionImage(formData)
  row.image_url = data.url
  ElMessage.success('图片上传成功')
}

async function uploadSpecialImage(option) {
  if (!currentTaskOpen.value) return
  const formData = new FormData()
  formData.append('file', option.file)
  const data = await api.uploadInspectionImage(formData)
  specialImageUrl.value = data.url
  ElMessage.success('特殊情况图片上传成功')
}

function normalizeItemType(type) {
  if (isOptionType(type)) return 'option'
  if (type === 'image') return 'image'
  return 'text'
}

function isOptionType(type) {
  return ['option', 'normal_abnormal', 'yes_no', 'radio', 'checkbox'].includes(type)
}

function optionList(item) {
  const text = item.options || (
    item.item_type === 'normal_abnormal' ? '正常,不正常' :
      item.item_type === 'yes_no' ? '是,否' :
        ''
  )
  return String(text)
    .split(/[,，\n]/)
    .map((option) => option.trim())
    .filter(Boolean)
}

function isTaskOpen(row) {
  return ['open', 'generated'].includes(row.task_status || row.status)
}

onMounted(load)
</script>

<style scoped>
.section-head {
  align-items: center;
  display: flex;
  gap: 12px;
  justify-content: space-between;
  margin-bottom: 14px;
}

.section-head h2 {
  font-size: 18px;
  margin: 0;
}

.section-head p {
  margin: 4px 0 0;
}

.detail-panel {
  margin-top: 16px;
}

.closed-alert {
  margin-bottom: 12px;
}

.special-section {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  margin-top: 14px;
  padding: 12px;
}

.special-title {
  color: #111827;
  font-weight: 700;
  margin-bottom: 8px;
}

.special-upload {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
}

.muted {
  color: #94a3b8;
}

@media (max-width: 760px) {
  .section-head {
    align-items: stretch;
    flex-direction: column;
  }
}
</style>
