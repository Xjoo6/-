<template>
  <div class="page">
    <div class="toolbar">
      <div class="toolbar-left">
        <el-input v-model="query.keyword" placeholder="搜索任务名称" style="width: 220px" @keyup.enter="load" />
        <el-select v-model="query.status" clearable placeholder="状态" style="width: 150px" @change="load">
          <el-option label="草稿" value="draft" />
          <el-option label="已生成" value="generated" />
          <el-option label="已发布" value="published" />
          <el-option label="已取消" value="cancelled" />
        </el-select>
        <el-select v-model="query.task_type" clearable placeholder="任务类型" style="width: 150px" @change="load">
          <el-option label="工作安排" value="work" />
          <el-option label="值班表" value="duty" />
          <el-option label="巡检" value="inspection" />
        </el-select>
        <el-button @click="load">搜索</el-button>
      </div>
      <div class="toolbar-right">
        <el-button
          type="danger"
          plain
          :disabled="!selectedRows.length"
          @click="batchRemove"
        >
          批量删除{{ selectedRows.length ? `（${selectedRows.length}）` : '' }}
        </el-button>
      </div>
    </div>

    <div class="panel">
      <el-table ref="tableRef" :data="rows" border stripe @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="46" />
        <el-table-column prop="task_name" label="任务名称" min-width="180" />
        <el-table-column prop="task_type" label="任务类型" width="110" />
        <el-table-column prop="schedule_mode" label="排班方式" width="110" />
        <el-table-column prop="status" label="状态" width="100" />
        <el-table-column prop="start_date" label="开始日期" width="120" />
        <el-table-column prop="end_date" label="结束日期" width="120" />
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column label="操作" width="440" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">查看</el-button>
            <el-button link type="primary" @click="copyTask(row)">复制</el-button>
            <el-button link type="primary" @click="openRegenerate(row)">再次生成</el-button>
            <el-button link type="primary" @click="downloadExcel(row)">Excel</el-button>
            <el-button link type="primary" @click="downloadDuty(row)">值班表</el-button>
            <el-button link type="primary" @click="downloadPdf(row)">PDF</el-button>
            <el-button link type="success" @click="publish(row)">发布</el-button>
            <el-button link type="danger" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-model:current-page="query.page"
        v-model:page-size="query.page_size"
        layout="total, prev, pager, next"
        :total="total"
        style="margin-top: 14px"
        @current-change="load"
      />
    </div>

    <el-dialog v-model="copyVisible" title="复制排班任务" width="520px">
      <el-form label-position="top">
        <el-form-item label="新任务名称">
          <el-input v-model="copyForm.task_name" />
        </el-form-item>
        <el-form-item label="新开始日期">
          <el-date-picker v-model="copyForm.start_date" value-format="YYYY-MM-DD" placeholder="不填写则保留原日期" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="copyVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCopy">复制</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="regenerateVisible" title="按原规则再次生成" width="560px">
      <el-alert
        title="系统会使用原任务保存的部门/小组/人员范围、规则模板和高级规则重新排班。人工排班任务请使用复制功能。"
        type="info"
        show-icon
        :closable="false"
        style="margin-bottom: 14px"
      />
      <el-form label-position="top">
        <el-form-item label="新任务名称">
          <el-input v-model="regenerateForm.task_name" />
        </el-form-item>
        <div class="form-grid">
          <el-form-item label="新开始日期">
            <el-date-picker v-model="regenerateForm.start_date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
          <el-form-item label="新结束日期">
            <el-date-picker v-model="regenerateForm.end_date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="regenerateVisible = false">取消</el-button>
        <el-button type="primary" @click="submitRegenerate">重新生成</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="visible" :title="current?.task_name || '排班详情'" size="84%">
      <div class="detail-actions">
        <el-button type="warning" @click="checkConflicts">冲突检测</el-button>
        <el-button @click="downloadExcel(current)">导出Excel</el-button>
        <el-button @click="downloadDuty(current)">导出值班表</el-button>
        <el-button type="success" @click="publish(current)">确认发布</el-button>
      </div>
      <el-alert
        v-if="conflicts.length"
        type="warning"
        show-icon
        :closable="false"
        :title="`发现 ${conflicts.length} 条冲突，请调整后再发布；仅空缺不影响发布`"
      />
      <el-tabs v-model="tab" style="margin-top: 12px">
        <el-tab-pane label="值班表预览" name="duty">
          <el-alert title="点击值班表格子可以直接调整对应人员。" type="info" show-icon :closable="false" />
          <DutyTablePreview v-if="dutyTable" :data="dutyTable" @cell-click="openCellEdit" />
          <el-empty v-else description="暂无值班表数据" />
        </el-tab-pane>
        <el-tab-pane label="明细表" name="detail">
          <el-table :data="results" border stripe>
            <el-table-column prop="weekday" label="星期" width="80" />
            <el-table-column prop="time_slot" label="时间段" />
            <el-table-column prop="position_name" label="岗位" />
            <el-table-column prop="person_name" label="人员" />
            <el-table-column prop="phone" label="手机号" />
            <el-table-column prop="conflict_status" label="状态" width="100" />
            <el-table-column prop="conflict_reason" label="冲突/空缺原因" min-width="220" />
            <el-table-column label="操作" width="90" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEdit(row)">调整</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-drawer>

    <el-dialog v-model="editVisible" title="调整排班明细" width="680px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="星期">
            <el-input-number v-model="editForm.weekday" :min="1" :max="7" style="width: 100%" />
          </el-form-item>
          <el-form-item label="时间段">
            <el-input v-model="editForm.time_slot" />
          </el-form-item>
          <el-form-item label="开始节次">
            <el-input-number v-model="editForm.start_section" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="结束节次">
            <el-input-number v-model="editForm.end_section" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="岗位">
            <el-input v-model="editForm.position_name" />
          </el-form-item>
          <el-form-item label="人员">
            <el-select v-model="editForm.person_id" clearable filterable style="width: 100%" @change="syncPhone">
              <el-option v-for="item in persons" :key="item.id" :label="`${item.name} ${item.phone || ''}`" :value="item.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="手机号">
            <el-input v-model="editForm.phone" />
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model="editForm.remark" type="textarea" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存并检测冲突</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="cellPickerVisible" title="选择要调整的记录" width="520px">
      <el-table :data="cellRecords" border stripe>
        <el-table-column prop="person_name" label="人员" />
        <el-table-column prop="phone" label="手机号" />
        <el-table-column prop="conflict_status" label="状态" />
        <el-table-column label="操作" width="90">
          <template #default="{ row }">
            <el-button link type="primary" @click="editCellRecord(row)">调整</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import DutyTablePreview from '../../components/DutyTablePreview.vue'
import { api } from '../../api'
import { downloadFile } from '../../utils/download'

const rows = ref([])
const persons = ref([])
const total = ref(0)
const tableRef = ref(null)
const selectedRows = ref([])
const visible = ref(false)
const copyVisible = ref(false)
const regenerateVisible = ref(false)
const editVisible = ref(false)
const cellPickerVisible = ref(false)
const current = ref(null)
const copySource = ref(null)
const regenerateSource = ref(null)
const currentResult = ref(null)
const results = ref([])
const conflicts = ref([])
const dutyTable = ref(null)
const cellRecords = ref([])
const tab = ref('duty')
const query = reactive({ page: 1, page_size: 20, keyword: '', status: '', task_type: '' })
const copyForm = reactive({ task_name: '', start_date: '' })
const regenerateForm = reactive({ task_name: '', start_date: '', end_date: '' })
const editForm = reactive({})

async function load() {
  const data = await api.listScheduleTasks(query)
  rows.value = data.items || []
  total.value = data.total || 0
  selectedRows.value = []
  tableRef.value?.clearSelection?.()
}

async function loadPersons() {
  const data = await api.listPersons({ page_size: 1000 })
  persons.value = data.items || []
}

async function refreshDetail() {
  if (!current.value?.id) return
  results.value = await api.scheduleResults(current.value.id)
  dutyTable.value = await api.dutyTable(current.value.id)
}

async function openDetail(row) {
  current.value = row
  visible.value = true
  tab.value = 'duty'
  conflicts.value = []
  await refreshDetail()
}

function copyTask(row) {
  copySource.value = row
  copyForm.task_name = `${row.task_name || '排班任务'}-副本`
  copyForm.start_date = ''
  copyVisible.value = true
}

async function submitCopy() {
  if (!copyForm.task_name.trim()) {
    ElMessage.warning('任务名称不能为空')
    return
  }
  await api.copyScheduleTask(copySource.value.id, {
    task_name: copyForm.task_name.trim(),
    start_date: copyForm.start_date || undefined
  })
  copyVisible.value = false
  ElMessage.success('复制成功，已生成草稿任务')
  load()
}

function openRegenerate(row) {
  regenerateSource.value = row
  regenerateForm.task_name = `${row.task_name || '排班任务'}-重新生成`
  regenerateForm.start_date = row.start_date || ''
  regenerateForm.end_date = row.end_date || ''
  regenerateVisible.value = true
}

async function submitRegenerate() {
  if (!regenerateForm.task_name.trim()) {
    ElMessage.warning('任务名称不能为空')
    return
  }
  await api.regenerateScheduleTask(regenerateSource.value.id, {
    task_name: regenerateForm.task_name.trim(),
    start_date: regenerateForm.start_date || undefined,
    end_date: regenerateForm.end_date || undefined
  })
  regenerateVisible.value = false
  ElMessage.success('重新生成成功')
  load()
}

function openEdit(row) {
  currentResult.value = row
  Object.assign(editForm, {
    weekday: row.weekday,
    time_slot: row.time_slot,
    start_section: row.start_section,
    end_section: row.end_section,
    position_name: row.position_name,
    person_id: row.person_id,
    phone: row.phone,
    remark: row.remark
  })
  editVisible.value = true
}

function openCellEdit(cell) {
  const validRecords = (cell.records || []).filter((item) => item.id)
  if (!validRecords.length) {
    ElMessage.warning('这个格子暂无可调整的排班记录')
    return
  }
  if (validRecords.length === 1) {
    editCellRecord(validRecords[0])
    return
  }
  cellRecords.value = validRecords
  cellPickerVisible.value = true
}

async function editCellRecord(record) {
  cellPickerVisible.value = false
  const row = results.value.find((item) => item.id === record.id)
  if (row) {
    openEdit(row)
    return
  }
  await refreshDetail()
  const refreshed = results.value.find((item) => item.id === record.id)
  if (refreshed) openEdit(refreshed)
}

function syncPhone(personId) {
  const person = persons.value.find((item) => item.id === personId)
  editForm.phone = person?.phone || ''
}

async function saveEdit() {
  await api.updateScheduleResult(currentResult.value.id, editForm)
  editVisible.value = false
  ElMessage.success('调整已保存')
  await checkConflicts(false)
}

async function checkConflicts(showMessage = true) {
  const data = await api.checkScheduleConflict({ task_id: current.value.id })
  conflicts.value = data.conflicts || []
  await refreshDetail()
  if (!showMessage) return
  if (data.count) {
    ElMessage.warning(`发现 ${data.count} 条冲突`)
    tab.value = 'detail'
  } else {
    ElMessage.success('未发现阻断发布的冲突')
  }
}

function downloadExcel(row) {
  if (!row?.id) return
  downloadFile(`/api/schedules/${row.id}/export-excel`, `schedule_${row.id}.xlsx`)
}

function downloadDuty(row) {
  if (!row?.id) return
  downloadFile(`/api/schedules/${row.id}/export-duty-excel`, `duty_table_${row.id}.xlsx`)
}

function downloadPdf(row) {
  if (!row?.id) return
  downloadFile(`/api/schedules/${row.id}/export-pdf`, `schedule_${row.id}.pdf`)
}

async function publish(row) {
  if (!row?.id) return
  await api.publishSchedule(row.id)
  ElMessage.success('发布成功')
  if (current.value?.id === row.id) current.value.status = 'published'
  load()
}

async function remove(row) {
  await ElMessageBox.confirm(`确认删除排班任务“${row.task_name}”？`, '提示')
  await api.deleteScheduleTask(row.id)
  ElMessage.success('删除成功')
  load()
}

function handleSelectionChange(selection) {
  selectedRows.value = selection
}

async function batchRemove() {
  if (!selectedRows.value.length) {
    ElMessage.warning('请先选择要删除的排班任务')
    return
  }
  await ElMessageBox.confirm(
    `确认删除选中的 ${selectedRows.value.length} 个排班任务？删除后对应明细也会一起删除。`,
    '批量删除确认',
    { type: 'warning' }
  )
  const ids = selectedRows.value.map((row) => row.id)
  const data = await api.batchDeleteScheduleTasks({ ids })
  ElMessage.success(`已删除 ${data.deleted || ids.length} 个排班任务`)
  if (current.value && ids.includes(current.value.id)) {
    visible.value = false
    current.value = null
  }
  await load()
}

onMounted(() => {
  load()
  loadPersons()
})
</script>

<style scoped>
.detail-actions {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  margin-bottom: 12px;
}
</style>
