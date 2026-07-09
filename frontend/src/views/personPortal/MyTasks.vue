<template>
  <div class="page">
    <section class="panel">
      <div class="section-head">
        <div>
          <h2>{{ pageTitle }}</h2>
          <p class="muted">默认显示完整表格；选择人员后，只显示选中人员的{{ typeName(taskType) }}内容。</p>
        </div>
        <el-button @click="load">刷新</el-button>
      </div>

      <el-tabs v-if="visibleScheduleTables.length" v-model="activeTableId" class="schedule-tabs">
        <el-tab-pane
          v-for="table in visibleScheduleTables"
          :key="table.task.id"
          :label="table.task.task_name"
          :name="String(table.task.id)"
        >
          <div class="table-toolbar">
            <el-tag>{{ typeName(table.task_type) }}</el-tag>
            <el-select
              v-model="selectedPeopleByTask[table.task.id]"
              multiple
              clearable
              filterable
              collapse-tags
              collapse-tags-tooltip
              placeholder="选择要查看的人员"
              style="min-width: 320px"
            >
              <el-option
                v-for="person in peopleOptions(table)"
                :key="person.id"
                :label="personLabel(person)"
                :value="person.id"
              />
            </el-select>
          </div>

          <DutyTablePreview
            v-if="table.task_type === 'duty' && table.duty_table"
            :data="filteredDutyTable(table)"
          />
          <div v-else-if="table.task_type === 'work'" class="work-table-wrap">
            <table class="work-table">
              <thead>
                <tr>
                  <th :colspan="workColumns(table).length || 1" class="title-cell">
                    {{ table.work_config?.title || table.task.task_name }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, rowIndex) in workRows(table)" :key="row.id || rowIndex">
                  <td
                    v-for="(column, columnIndex) in workColumns(table)"
                    v-show="!isWorkCellCovered(table, rowIndex, columnIndex)"
                    :key="column.id || columnIndex"
                    :rowspan="workCellSpan(table, rowIndex, columnIndex).rowspan"
                    :colspan="workCellSpan(table, rowIndex, columnIndex).colspan"
                    :class="{ 'member-input-column': column.member_input }"
                    :style="{ width: `${column.width || 140}px` }"
                  >
                    <div class="cell-text">{{ workCellText(table, row, column, rowIndex) }}</div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <el-empty v-else description="暂无可预览表格" />
        </el-tab-pane>
      </el-tabs>
      <el-empty v-else :description="emptyTableText" />
    </section>

    <section class="panel">
      <div class="section-head">
        <h2>{{ detailTitle }}</h2>
      </div>
      <el-table :data="visibleRows" border stripe>
        <el-table-column prop="task_name" label="任务名称" min-width="180" />
        <el-table-column prop="task_type" label="类型" width="100">
          <template #default="{ row }">{{ typeName(row.task_type) }}</template>
        </el-table-column>
        <el-table-column prop="date" label="日期" width="120" />
        <el-table-column prop="weekday" label="星期" width="80" />
        <el-table-column prop="time_slot" label="时间段" width="130" />
        <el-table-column prop="position_name" label="岗位" min-width="140" />
        <el-table-column prop="location_name" label="地点" min-width="120" />
        <el-table-column prop="phone" label="联系电话" width="140" />
        <el-table-column prop="status" label="状态" width="100" />
        <el-table-column prop="remark" label="备注" min-width="180" />
        <el-table-column label="成员填写" min-width="220">
          <template #default="{ row }">
            <span v-if="!row.member_input_required" class="muted">无需填写</span>
            <div v-else class="member-input-status">
              <el-tag :type="row.member_input_submitted_at ? 'success' : 'warning'" size="small">
                {{ row.member_input_submitted_at ? '已提交' : '待提交' }}
              </el-tag>
              <div v-if="row.member_input_content" class="content-preview">{{ row.member_input_content }}</div>
              <a v-if="row.member_input_file_url" :href="row.member_input_file_url" target="_blank">查看附件</a>
              <el-button link type="primary" @click="openSubmit(row)">
                {{ row.member_input_submitted_at ? '重新提交' : '填写上传' }}
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <el-dialog v-model="submitVisible" title="填写任务内容" width="560px">
      <el-form label-position="top">
        <el-form-item label="填写内容">
          <el-input v-model="submitForm.content" type="textarea" :rows="5" placeholder="请输入需要提交的内容" />
        </el-form-item>
        <el-form-item label="上传附件">
          <input type="file" @change="selectFile" />
          <div v-if="selectedFile" class="muted">已选择：{{ selectedFile.name }}</div>
          <a v-else-if="currentRow?.member_input_file_url" :href="currentRow.member_input_file_url" target="_blank">当前附件</a>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="submitVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitMemberInput">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import DutyTablePreview from '../../components/DutyTablePreview.vue'
import { api } from '../../api'

const props = defineProps({
  taskType: {
    type: String,
    default: ''
  }
})

const rows = ref([])
const scheduleTables = ref([])
const activeTableId = ref('')
const selectedPeopleByTask = reactive({})
const submitVisible = ref(false)
const submitting = ref(false)
const currentRow = ref(null)
const selectedFile = ref(null)
const submitForm = reactive({
  content: ''
})

const taskType = computed(() => props.taskType || '')
const visibleRows = computed(() => rows.value.filter((row) => !taskType.value || row.task_type === taskType.value))
const visibleScheduleTables = computed(() => scheduleTables.value.filter((table) => !taskType.value || table.task_type === taskType.value))
const pageTitle = computed(() => taskType.value === 'duty' ? '我的值班表' : '我的工作表')
const detailTitle = computed(() => taskType.value === 'duty' ? '我的值班明细' : '我的工作明细')
const emptyTableText = computed(() => taskType.value === 'duty' ? '暂无值班安排' : '暂无工作安排')

async function load() {
  const [detailRows, tableRows] = await Promise.all([
    api.mySchedules(),
    api.myScheduleTables()
  ])
  rows.value = detailRows || []
  scheduleTables.value = tableRows || []
}

function typeName(type) {
  if (type === 'duty') return '值班'
  if (type === 'work') return '工作'
  if (type === 'inspection') return '巡检'
  return type || '-'
}

function personLabel(person) {
  return person.phone ? `${person.name} ${person.phone}` : person.name
}

function peopleOptions(table) {
  const map = new Map()
  ;(table.results || []).forEach((result) => {
    if (!result.person_id) return
    map.set(Number(result.person_id), {
      id: Number(result.person_id),
      name: result.person_name || `人员${result.person_id}`,
      phone: result.phone || ''
    })
  })
  return Array.from(map.values()).sort((a, b) => a.id - b.id)
}

function selectedSet(table) {
  const values = selectedPeopleByTask[table.task.id] || []
  return new Set(values.map((item) => Number(item)))
}

function resultVisible(table, result) {
  const selected = selectedSet(table)
  return !selected.size || selected.has(Number(result.person_id))
}

function filteredDutyTable(table) {
  const source = table.duty_table || {}
  const selected = selectedSet(table)
  if (!selected.size) return source

  const matrix = {}
  const cells = {}
  Object.entries(source.cells || {}).forEach(([slotKey, row]) => {
    Object.entries(row || {}).forEach(([weekday, records]) => {
      const filtered = (records || []).filter((record) => selected.has(Number(record.person_id)))
      if (!filtered.length) return
      cells[slotKey] = cells[slotKey] || {}
      cells[slotKey][weekday] = filtered
      matrix[slotKey] = matrix[slotKey] || {}
      matrix[slotKey][weekday] = filtered.map((record) => {
        return record.phone ? `${record.person_name}\n${record.phone}` : record.person_name
      }).join('\n')
    })
  })

  return {
    ...source,
    matrix,
    cells,
    contacts: (source.contacts || []).filter((contact) => selected.has(Number(contact.id)))
  }
}

function workColumns(table) {
  return table.work_config?.columns || []
}

function workRows(table) {
  return table.work_config?.rows || []
}

function workCellRange(table, merge) {
  const rows = workRows(table)
  const columns = workColumns(table)
  const row = rows.findIndex((item) => item.id === merge.row_id)
  const column = columns.findIndex((item) => item.id === merge.column_id)
  return {
    startRow: row,
    endRow: row + Number(merge.rowspan || 1) - 1,
    startColumn: column,
    endColumn: column + Number(merge.colspan || 1) - 1
  }
}

function workMergeAt(table, rowIndex, columnIndex) {
  return (table.work_config?.merges || []).find((merge) => {
    const range = workCellRange(table, merge)
    return rowIndex >= range.startRow &&
      rowIndex <= range.endRow &&
      columnIndex >= range.startColumn &&
      columnIndex <= range.endColumn
  })
}

function isWorkCellCovered(table, rowIndex, columnIndex) {
  const merge = workMergeAt(table, rowIndex, columnIndex)
  if (!merge) return false
  const range = workCellRange(table, merge)
  return rowIndex !== range.startRow || columnIndex !== range.startColumn
}

function workCellSpan(table, rowIndex, columnIndex) {
  const merge = workMergeAt(table, rowIndex, columnIndex)
  if (!merge) return { rowspan: 1, colspan: 1 }
  const range = workCellRange(table, merge)
  if (rowIndex !== range.startRow || columnIndex !== range.startColumn) {
    return { rowspan: 1, colspan: 1 }
  }
  return {
    rowspan: Number(merge.rowspan || 1),
    colspan: Number(merge.colspan || 1)
  }
}

function parseResultCell(result, columns) {
  const remark = String(result.remark || '')
  const marker = remark.match(/\[cell:([^:\]]+):([^\]]+)\]/)
  const rowMatch = remark.match(/第\s*(\d+)\s*行/)
  let columnId = marker?.[2] || ''
  if (!columnId) {
    const label = remark.match(/\/\s*(.*?)(?:\s*\[cell:|$)/)?.[1]?.trim() || ''
    columnId = columns.find((column) => String(column.label || '').trim() === label)?.id || ''
  }
  return {
    rowIndex: rowMatch ? Number(rowMatch[1]) - 1 : null,
    columnId
  }
}

function workResultsForCell(table, rowIndex, column) {
  const columns = workColumns(table)
  return (table.results || []).filter((result) => {
    if (!resultVisible(table, result)) return false
    const meta = parseResultCell(result, columns)
    if (meta.rowIndex !== rowIndex) return false
    if (meta.columnId) return meta.columnId === column.id
    return !column.member_input
  })
}

function workRowResults(table, rowIndex) {
  const columns = workColumns(table)
  return (table.results || []).filter((result) => {
    if (!resultVisible(table, result)) return false
    return parseResultCell(result, columns).rowIndex === rowIndex
  })
}

function workCellText(table, row, column, rowIndex) {
  if (column.member_input) {
    const submits = workRowResults(table, rowIndex)
      .map((result) => {
        if (result.member_input_content) return `${result.person_name}: ${result.member_input_content}`
        if (result.member_input_file_url) return `${result.person_name}: 已上传附件`
        return result.member_input_required ? `${result.person_name}: 待提交` : ''
      })
      .filter(Boolean)
    return submits.join('\n') || '成员填写/上传'
  }

  const assigned = workResultsForCell(table, rowIndex, column)
  if (assigned.length) {
    return assigned.map((result) => result.person_name || `人员${result.person_id}`).join('、')
  }
  return row.cells?.[column.id] || ''
}

function openSubmit(row) {
  currentRow.value = row
  submitForm.content = row.member_input_content || ''
  selectedFile.value = null
  submitVisible.value = true
}

function selectFile(event) {
  selectedFile.value = event.target.files?.[0] || null
}

async function submitMemberInput() {
  if (!currentRow.value) return
  const formData = new FormData()
  formData.append('content', submitForm.content || '')
  if (selectedFile.value) formData.append('file', selectedFile.value)
  submitting.value = true
  try {
    await api.submitMyScheduleInput(currentRow.value.id, formData)
    ElMessage.success('提交成功')
    submitVisible.value = false
    await load()
  } finally {
    submitting.value = false
  }
}

watch(
  visibleScheduleTables,
  (tables) => {
    if (!tables.length) {
      activeTableId.value = ''
      return
    }
    if (!tables.some((table) => String(table.task.id) === activeTableId.value)) {
      activeTableId.value = String(tables[0].task.id)
    }
  },
  { immediate: true }
)

onMounted(load)
</script>

<style scoped>
.panel + .panel {
  margin-top: 18px;
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}

.section-head h2 {
  margin: 0;
  font-size: 18px;
}

.schedule-tabs {
  margin-top: 6px;
}

.table-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.work-table-wrap {
  overflow-x: auto;
}

.work-table {
  width: 100%;
  min-width: 680px;
  border-collapse: collapse;
  table-layout: fixed;
  background: #fff;
}

.work-table th,
.work-table td {
  border: 1px solid #111827;
  padding: 10px;
  text-align: center;
  vertical-align: middle;
}

.title-cell {
  font-size: 20px;
  line-height: 1.35;
}

.cell-text {
  min-height: 34px;
  white-space: pre-line;
  line-height: 1.6;
  word-break: break-word;
}

.member-input-column {
  background: #f0f7ff;
  color: #1d4ed8;
  font-weight: 600;
}

.member-input-status {
  display: grid;
  gap: 6px;
  align-items: start;
}

.content-preview {
  max-width: 220px;
  color: #475569;
  white-space: pre-wrap;
  word-break: break-word;
}

.muted {
  color: #94a3b8;
}

@media (max-width: 768px) {
  .section-head,
  .table-toolbar {
    align-items: stretch;
    flex-direction: column;
  }

  .table-toolbar :deep(.el-select) {
    width: 100%;
    min-width: 0 !important;
  }
}
</style>
