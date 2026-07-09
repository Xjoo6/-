<template>
  <div class="page">
    <div class="template-tabs">
      <el-segmented v-model="activeType" :options="typeOptions" @change="load" />
    </div>

    <div class="toolbar">
      <div class="toolbar-left">
        <el-input v-model="query.keyword" placeholder="搜索模板" style="width: 240px" clearable @keyup.enter="load" />
        <el-button @click="load">搜索</el-button>
      </div>
      <div class="toolbar-right">
        <ImportExportButtons :import-api="api.importTemplates" export-url="/api/templates/export" @imported="load" />
        <el-button type="primary" @click="openTemplate()">新增{{ activeTypeName }}</el-button>
      </div>
    </div>

    <div class="panel">
      <el-table :data="rows" border stripe>
        <el-table-column prop="template_name" label="模板名称" min-width="180" />
        <el-table-column label="模板类型" width="140">
          <template #default="{ row }">{{ templateTypeName(row.template_type) }}</template>
        </el-table-column>
        <el-table-column prop="description" label="说明" min-width="220" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'enabled' ? 'success' : 'info'">
              {{ row.status === 'enabled' ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="300" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.template_type === 'duty'" link type="primary" @click="openDutyDesigner(row)">表格设置</el-button>
            <el-button v-else-if="row.template_type === 'work'" link type="primary" @click="openWorkDesigner(row)">表格设置</el-button>
            <el-button v-else link type="primary" @click="openDetail(row)">配置项</el-button>
            <el-button link type="primary" @click="openTemplate(row)">编辑</el-button>
            <el-popconfirm title="确认删除？" @confirm="remove(row)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="templateVisible" :title="templateForm.id ? '编辑模板' : '新增模板'" width="640px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="模板名称"><el-input v-model="templateForm.template_name" /></el-form-item>
          <el-form-item label="模板类型">
            <el-select v-model="templateForm.template_type" style="width: 100%">
              <el-option label="工作模板" value="work" />
              <el-option label="巡检模板" value="inspection" />
              <el-option label="值班模板" value="duty" />
            </el-select>
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="templateForm.status" style="width: 100%">
              <el-option label="启用" value="enabled" />
              <el-option label="停用" value="disabled" />
            </el-select>
          </el-form-item>
          <el-form-item label="说明"><el-input v-model="templateForm.description" type="textarea" /></el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="templateVisible = false">取消</el-button>
        <el-button type="primary" @click="saveTemplate">保存</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="dutyDesignerVisible" :title="`${current?.template_name || ''} - 值班表设置`" size="92%">
      <div v-if="current" class="duty-designer">
        <div class="designer-head">
          <div class="designer-fields">
            <el-input v-model="dutyConfig.title" placeholder="表头，例如：1214值班表 第20周" />
            <el-input v-model="dutyConfig.corner_header" placeholder="左上角表头，可留空" />
            <el-input v-model="dutyConfig.row_header" placeholder="行头标题，例如：时间" />
            <el-input v-model="dutyConfig.side_header" placeholder="右侧名单标题，例如：联系方式" />
            <el-switch v-model="dutyConfig.show_contacts" active-text="应用后显示联系人列" />
          </div>
          <div class="designer-actions">
            <el-button @click="resetDutyConfig">恢复示例表</el-button>
            <el-button type="primary" :loading="dutySaving" @click="saveDutyConfig">保存值班模板</el-button>
          </div>
        </div>

        <div class="designer-grid">
          <div class="config-panel">
            <div class="section-title">
              <strong>列头</strong>
              <el-button size="small" @click="addColumn">新增列</el-button>
            </div>
            <el-table :data="dutyConfig.columns" border size="small">
              <el-table-column label="列名">
                <template #default="{ row }"><el-input v-model="row.label" /></template>
              </el-table-column>
              <el-table-column label="星期" width="120">
                <template #default="{ row }">
                  <el-input-number v-model="row.weekday" :min="1" :max="7" controls-position="right" />
                </template>
              </el-table-column>
              <el-table-column label="操作" width="80">
                <template #default="{ $index }">
                  <el-button link type="danger" @click="removeColumn($index)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>

            <div class="section-title row-title">
              <strong>行头</strong>
              <el-button size="small" @click="addRow">新增行</el-button>
            </div>
            <el-table :data="dutyConfig.rows" border size="small">
              <el-table-column label="分组" width="90">
                <template #default="{ row }"><el-input v-model="row.group" placeholder="上午" /></template>
              </el-table-column>
              <el-table-column label="行名" min-width="120">
                <template #default="{ row }"><el-input v-model="row.label" placeholder="第一二节" @change="syncRowTimeSlot(row)" /></template>
              </el-table-column>
              <el-table-column label="开始" width="88">
                <template #default="{ row }"><el-input-number v-model="row.start_section" :min="1" controls-position="right" /></template>
              </el-table-column>
              <el-table-column label="结束" width="88">
                <template #default="{ row }"><el-input-number v-model="row.end_section" :min="1" controls-position="right" /></template>
              </el-table-column>
              <el-table-column label="人数" width="88">
                <template #default="{ row }"><el-input-number v-model="row.need_people" :min="1" controls-position="right" /></template>
              </el-table-column>
              <el-table-column label="岗位" min-width="110">
                <template #default="{ row }"><el-input v-model="row.position_name" placeholder="值班" /></template>
              </el-table-column>
              <el-table-column label="操作" width="80">
                <template #default="{ $index }">
                  <el-button link type="danger" @click="removeRow($index)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>

          <div class="table-editor">
            <div class="section-title">
              <strong>表格内容</strong>
              <span class="muted">单元格可以预填文字；自动排班应用后会用排出来的人覆盖对应格子。</span>
            </div>
            <div class="duty-table-wrap">
              <table class="edit-duty-table">
                <thead>
                  <tr>
                    <th class="edit-title" :colspan="2 + dutyConfig.columns.length">{{ dutyConfig.title || '值班表' }}</th>
                  </tr>
                  <tr>
                    <th>{{ dutyConfig.corner_header }}</th>
                    <th>{{ dutyConfig.row_header || '时间段' }}</th>
                    <th v-for="column in dutyConfig.columns" :key="column.id">{{ column.label }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, index) in dutyConfig.rows" :key="row.id">
                    <td v-if="isDutyGroupStart(index)" :rowspan="dutyGroupRowspan(index)" class="group-cell">{{ row.group }}</td>
                    <td class="slot-cell">{{ row.label }}</td>
                    <td v-for="column in dutyConfig.columns" :key="column.id">
                      <el-input
                        v-model="dutyConfig.cells[row.id][column.id]"
                        type="textarea"
                        :rows="2"
                        resize="none"
                        placeholder="可留空"
                      />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>

    <el-drawer v-model="workDesignerVisible" :title="`${current?.template_name || ''} - 工作模板设置`" size="94%">
      <div v-if="current" class="work-designer">
        <div class="designer-head">
          <div class="designer-fields">
            <el-input v-model="workConfig.title" placeholder="表头，例如：四六级考场布置安排" />
          </div>
          <div class="designer-actions">
            <el-button @click="resetWorkConfig">清空模板</el-button>
            <el-button type="primary" :loading="workSaving" @click="saveWorkConfig">保存工作模板</el-button>
          </div>
        </div>

        <div class="designer-grid work-grid">
          <div class="table-editor">
            <div class="section-title">
              <strong>自由 Excel 表格</strong>
              <span class="muted">这里只维护工作表的排版和预填内容；应用后按照这个版式手动补充信息。</span>
            </div>

            <div class="excel-actions">
              <el-button size="small" @click="addWorkColumn">新增列</el-button>
              <el-button size="small" type="success" plain @click="addWorkMemberInputColumn">新增成员填写列</el-button>
              <el-button size="small" @click="addWorkRow">新增行</el-button>
              <el-button size="small" type="primary" plain :disabled="!workSelectionRange" @click="mergeSelectedWorkCells">合并选中</el-button>
              <el-button size="small" plain :disabled="!selectedWorkMerge" @click="unmergeSelectedWorkCell">取消合并</el-button>
            </div>

            <el-table :data="workConfig.columns" border size="small" class="column-config-table">
              <el-table-column label="列名" min-width="120">
                <template #default="{ row }"><el-input v-model="row.label" /></template>
              </el-table-column>
              <el-table-column label="宽度" width="110">
                <template #default="{ row }"><el-input-number v-model="row.width" :min="80" controls-position="right" /></template>
              </el-table-column>
              <el-table-column label="成员填写" width="110">
                <template #default="{ row }"><el-switch v-model="row.member_input" /></template>
              </el-table-column>
              <el-table-column label="操作" width="80">
                <template #default="{ $index }">
                  <el-button link type="danger" @click="removeWorkColumn($index)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>

            <div class="section-title row-title">
              <strong>表格内容</strong>
            </div>
            <div class="duty-table-wrap">
              <table class="edit-duty-table work-preview-table excel-edit-table">
                <thead>
                  <tr>
                    <th class="edit-title" :colspan="workConfig.columns.length + 1">{{ workConfig.title }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, rowIndex) in workConfig.rows" :key="row.id">
                    <td
                      v-for="(column, columnIndex) in workConfig.columns"
                      v-show="!isWorkCellCovered(rowIndex, columnIndex)"
                      :key="column.id"
                      :rowspan="workCellSpan(rowIndex, columnIndex).rowspan"
                      :colspan="workCellSpan(rowIndex, columnIndex).colspan"
                      :class="{
                        'work-selected-cell': isWorkCellSelected(rowIndex, columnIndex),
                        'work-merged-cell': workCellSpan(rowIndex, columnIndex).merged
                      }"
                      @mousedown="startWorkSelection(rowIndex, columnIndex)"
                      @mouseenter="extendWorkSelection(rowIndex, columnIndex)"
                      @mouseup="finishWorkSelection"
                    >
                      <el-input
                        v-model="row.cells[column.id]"
                        type="textarea"
                        :rows="2"
                        resize="none"
                      />
                    </td>
                    <td class="operation-cell">
                      <el-button link type="danger" @click="removeWorkRow(rowIndex)">删除</el-button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>

    <el-drawer v-model="detailVisible" :title="current?.template_name || '模板配置项'" size="82%">
      <div v-if="current" class="detail">
        <el-descriptions border :column="3">
          <el-descriptions-item label="模板名称">{{ current.template_name }}</el-descriptions-item>
          <el-descriptions-item label="模板类型">{{ templateTypeName(current.template_type) }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ current.status === 'enabled' ? '启用' : '停用' }}</el-descriptions-item>
          <el-descriptions-item label="说明" :span="3">{{ current.description }}</el-descriptions-item>
        </el-descriptions>

        <div v-if="current.template_type === 'work'" class="detail-section">
          <div class="toolbar">
            <strong>工作任务项</strong>
            <el-button type="primary" @click="openItem()">新增任务项</el-button>
          </div>
          <el-table :data="items" border stripe>
            <el-table-column prop="item_name" label="事项/岗位" min-width="140" />
            <el-table-column prop="weekday" label="星期" width="80" />
            <el-table-column prop="time_slot" label="时间段" width="120" />
            <el-table-column prop="need_people" label="人数" width="80" />
            <el-table-column prop="required_task_type" label="任务类型" width="120" />
            <el-table-column prop="remark" label="备注" min-width="160" />
            <el-table-column label="操作" width="130">
              <template #default="{ row }">
                <el-button link type="primary" @click="openItem(row)">编辑</el-button>
                <el-button link type="danger" @click="deleteItem(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div v-if="current.template_type === 'inspection'" class="detail-section">
          <div class="toolbar">
            <strong>巡检检查项</strong>
            <el-button type="primary" @click="openCheckItem()">新增检查项</el-button>
          </div>
          <el-table :data="checkItems" border stripe>
            <el-table-column prop="item_name" label="检查项名称" min-width="180" />
            <el-table-column prop="item_type" label="填写类型" width="140" />
            <el-table-column prop="options" label="选项内容" min-width="160" />
            <el-table-column prop="required" label="必填" width="80" />
            <el-table-column prop="default_value" label="默认值" width="120" />
            <el-table-column prop="remark" label="备注" min-width="160" />
            <el-table-column label="操作" width="130">
              <template #default="{ row }">
                <el-button link type="primary" @click="openCheckItem(row)">编辑</el-button>
                <el-button link type="danger" @click="deleteCheckItem(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </el-drawer>

    <el-dialog v-model="itemVisible" :title="itemForm.id ? '编辑模板任务项' : '新增模板任务项'" width="760px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="岗位/事项名称"><el-input v-model="itemForm.item_name" /></el-form-item>
          <el-form-item label="日期"><el-date-picker v-model="itemForm.date" value-format="YYYY-MM-DD" style="width: 100%" /></el-form-item>
          <el-form-item label="星期(1-7)"><el-input-number v-model="itemForm.weekday" :min="1" :max="7" style="width: 100%" /></el-form-item>
          <el-form-item label="时间段"><el-input v-model="itemForm.time_slot" placeholder="第一二节" /></el-form-item>
          <el-form-item label="开始节次"><el-input-number v-model="itemForm.start_section" :min="1" style="width: 100%" /></el-form-item>
          <el-form-item label="结束节次"><el-input-number v-model="itemForm.end_section" :min="1" style="width: 100%" /></el-form-item>
          <el-form-item label="需要人数"><el-input-number v-model="itemForm.need_people" :min="1" style="width: 100%" /></el-form-item>
          <el-form-item label="任务类型"><el-input v-model="itemForm.required_task_type" placeholder="值班 / 安检 / 巡检" /></el-form-item>
          <el-form-item label="地点"><el-input v-model="itemForm.location_name" /></el-form-item>
          <el-form-item label="排序"><el-input-number v-model="itemForm.sort_order" :min="0" style="width: 100%" /></el-form-item>
          <el-form-item label="备注"><el-input v-model="itemForm.remark" type="textarea" /></el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="itemVisible = false">取消</el-button>
        <el-button type="primary" @click="saveItem">保存任务项</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="checkVisible" :title="checkForm.id ? '编辑巡检检查项' : '新增巡检检查项'" width="700px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="检查项名称"><el-input v-model="checkForm.item_name" /></el-form-item>
          <el-form-item label="填写类型">
            <el-select v-model="checkForm.item_type" style="width: 100%" @change="syncCheckTypeDefaults">
              <el-option label="文本输入" value="text" />
              <el-option label="选项" value="option" />
              <el-option label="图片上传" value="image" />
            </el-select>
          </el-form-item>
          <el-form-item v-if="checkForm.item_type === 'option'" label="选项内容">
            <el-input v-model="checkForm.options" placeholder="例如：正常,不正常；多个选项用逗号分隔" />
          </el-form-item>
          <el-form-item label="是否必填">
            <el-select v-model="checkForm.required" style="width: 100%">
              <el-option label="是" :value="true" />
              <el-option label="否" :value="false" />
            </el-select>
          </el-form-item>
          <el-form-item label="默认值"><el-input v-model="checkForm.default_value" /></el-form-item>
          <el-form-item label="排序"><el-input-number v-model="checkForm.sort_order" :min="0" style="width: 100%" /></el-form-item>
          <el-form-item label="备注"><el-input v-model="checkForm.remark" type="textarea" /></el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="checkVisible = false">取消</el-button>
        <el-button type="primary" @click="saveCheckItem">保存检查项</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import ImportExportButtons from '../../components/ImportExportButtons.vue'
import { api } from '../../api'

const typeOptions = [
  { label: '值班模板', value: 'duty' },
  { label: '工作模板', value: 'work' },
  { label: '巡检模板', value: 'inspection' }
]

const rows = ref([])
const current = ref(null)
const items = ref([])
const checkItems = ref([])
const activeType = ref('duty')
const query = reactive({ page: 1, page_size: 50, keyword: '' })
const templateVisible = ref(false)
const detailVisible = ref(false)
const dutyDesignerVisible = ref(false)
const workDesignerVisible = ref(false)
const dutySaving = ref(false)
const workSaving = ref(false)
const itemVisible = ref(false)
const checkVisible = ref(false)
const templateForm = reactive({})
const itemForm = reactive({})
const checkForm = reactive({})
const dutyConfig = reactive(defaultDutyConfig())
const workConfig = reactive(defaultWorkConfig())
const workSelection = reactive({ dragging: false, start: null, end: null })

const activeTypeName = computed(() => templateTypeName(activeType.value))
const workSelectionRange = computed(() => {
  if (!workSelection.start || !workSelection.end) return null
  const startRow = Math.min(workSelection.start.row, workSelection.end.row)
  const endRow = Math.max(workSelection.start.row, workSelection.end.row)
  const startColumn = Math.min(workSelection.start.column, workSelection.end.column)
  const endColumn = Math.max(workSelection.start.column, workSelection.end.column)
  if (startRow === endRow && startColumn === endColumn) return null
  return { startRow, endRow, startColumn, endColumn }
})
const selectedWorkMerge = computed(() => {
  const cell = workSelection.end || workSelection.start
  if (!cell) return null
  return workMergeAt(cell.row, cell.column)
})

watch(activeType, () => {
  query.keyword = ''
})

async function load() {
  const data = await api.listTemplates({ ...query, template_type: activeType.value })
  rows.value = data.items || []
}

function reset(target, value) {
  Object.keys(target).forEach((key) => delete target[key])
  Object.assign(target, value)
}

function templateTypeName(type) {
  if (type === 'duty') return '值班模板'
  if (type === 'work') return '工作模板'
  return '巡检模板'
}

function openTemplate(row = null) {
  current.value = row
  reset(templateForm, row || { template_name: '', template_type: activeType.value, status: 'enabled', description: '' })
  templateVisible.value = true
}

async function saveTemplate() {
  if (!templateForm.template_name) {
    ElMessage.warning('请填写模板名称')
    return
  }
  if (templateForm.id) await api.updateTemplate(templateForm.id, templateForm)
  else await api.createTemplate(templateForm)
  ElMessage.success('保存成功')
  templateVisible.value = false
  activeType.value = templateForm.template_type || activeType.value
  await load()
}

async function openDutyDesigner(row) {
  current.value = row
  const config = await api.getDutyConfig(row.id)
  resetDutyConfigState(config)
  dutyDesignerVisible.value = true
}

function resetDutyConfigState(config) {
  reset(dutyConfig, normalizeDutyConfig(config || defaultDutyConfig()))
}

function defaultDutyConfig() {
  return {
    title: '1214值班表 第20周',
    corner_header: '',
    row_header: '时间',
    side_header: '联系方式',
    show_contacts: true,
    columns: [
      { id: uniqueId('weekday'), label: '星期一', weekday: 1 },
      { id: uniqueId('weekday'), label: '星期二', weekday: 2 },
      { id: uniqueId('weekday'), label: '星期三', weekday: 3 },
      { id: uniqueId('weekday'), label: '星期四', weekday: 4 },
      { id: uniqueId('weekday'), label: '星期五', weekday: 5 }
    ],
    rows: [
      { id: uniqueId('slot'), group: '上午', label: '第一二节', time_slot: '第一二节', start_section: 1, end_section: 2, need_people: 1, position_name: '值班' },
      { id: uniqueId('slot'), group: '上午', label: '第三四节', time_slot: '第三四节', start_section: 3, end_section: 4, need_people: 1, position_name: '值班' },
      { id: uniqueId('slot'), group: '下午', label: '第七八节', time_slot: '第七八节', start_section: 7, end_section: 8, need_people: 1, position_name: '值班' },
      { id: uniqueId('slot'), group: '下午', label: '第九十节', time_slot: '第九十节', start_section: 9, end_section: 10, need_people: 1, position_name: '值班' }
    ],
    cells: {}
  }
}

function normalizeDutyConfig(config) {
  const normalized = {
    ...defaultDutyConfig(),
    ...config,
    columns: (config.columns || []).map((column, index) => ({
      id: column.id || uniqueId('weekday'),
      label: column.label || `星期${index + 1}`,
      weekday: column.weekday || index + 1
    })),
    rows: (config.rows || []).map((row, index) => ({
      id: row.id || uniqueId('slot'),
      group: row.group || '',
      label: row.label || row.time_slot || `第${index + 1}行`,
      time_slot: row.time_slot || row.label || `第${index + 1}行`,
      start_section: row.start_section || 1,
      end_section: row.end_section || row.start_section || 1,
      need_people: row.need_people || 1,
      position_name: row.position_name || '值班'
    })),
    cells: config.cells || {}
  }
  ensureDutyCells(normalized)
  return normalized
}

function uniqueId(prefix) {
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

function ensureDutyCells(config = dutyConfig) {
  config.rows.forEach((row) => {
    if (!config.cells[row.id]) config.cells[row.id] = {}
    config.columns.forEach((column) => {
      if (config.cells[row.id][column.id] === undefined) config.cells[row.id][column.id] = ''
    })
  })
}

function addColumn() {
  const next = dutyConfig.columns.length + 1
  const column = { id: uniqueId('weekday'), label: `星期${next}`, weekday: Math.min(next, 7) }
  dutyConfig.columns.push(column)
  ensureDutyCells()
}

function removeColumn(index) {
  const [removed] = dutyConfig.columns.splice(index, 1)
  if (removed) {
    dutyConfig.rows.forEach((row) => {
      delete dutyConfig.cells[row.id]?.[removed.id]
    })
  }
}

function addRow() {
  const row = {
    id: uniqueId('slot'),
    group: dutyConfig.rows.at(-1)?.group || '',
    label: '新时间段',
    time_slot: '新时间段',
    start_section: 1,
    end_section: 2,
    need_people: 1,
    position_name: '值班'
  }
  dutyConfig.rows.push(row)
  ensureDutyCells()
}

function removeRow(index) {
  const [removed] = dutyConfig.rows.splice(index, 1)
  if (removed) delete dutyConfig.cells[removed.id]
}

function syncRowTimeSlot(row) {
  row.time_slot = row.label
}

function resetDutyConfig() {
  resetDutyConfigState(defaultDutyConfig())
}

function isDutyGroupStart(index) {
  if (index === 0) return true
  return (dutyConfig.rows[index]?.group || '') !== (dutyConfig.rows[index - 1]?.group || '')
}

function dutyGroupRowspan(index) {
  const group = dutyConfig.rows[index]?.group || ''
  let count = 0
  for (let cursor = index; cursor < dutyConfig.rows.length; cursor += 1) {
    if ((dutyConfig.rows[cursor]?.group || '') !== group) break
    count += 1
  }
  return count || 1
}

async function saveDutyConfig() {
  if (!dutyConfig.columns.length || !dutyConfig.rows.length) {
    ElMessage.warning('请至少保留一列和一行')
    return
  }
  dutySaving.value = true
  try {
    ensureDutyCells()
    await api.updateDutyConfig(current.value.id, dutyConfig)
    ElMessage.success('值班模板已保存')
    await load()
  } finally {
    dutySaving.value = false
  }
}

async function openWorkDesigner(row) {
  current.value = row
  const config = await api.getWorkConfig(row.id)
  resetWorkConfigState(config)
  workDesignerVisible.value = true
}

function resetWorkConfigState(config) {
  reset(workConfig, normalizeWorkConfig(config || defaultWorkConfig()))
}

function defaultWorkConfig() {
  const columnId = uniqueId('col')
  return {
    title: '',
    columns: [
      { id: columnId, label: '', width: 160, member_input: false }
    ],
    rows: [
      { id: uniqueId('row'), cells: { [columnId]: '' } }
    ],
    merges: []
  }
  const content = '门外:小物品放置处贴纸，一张大桌子或两张小桌子，每四个考场放张椅子；\n室内:黑板右边是考试安排海报，左边是考场注意事项贴纸；\n考号标签贴到桌子左上角'
  const columns = [
    { id: uniqueId('col'), label: '时间段', width: 130 },
    { id: uniqueId('col'), label: '组-人员', width: 190 },
    { id: uniqueId('col'), label: '教室号', width: 120 },
    { id: uniqueId('col'), label: '布置内容', width: 340 }
  ]
  const row = (time, group, task, rowContent) => ({
    id: uniqueId('row'),
    cells: {
      [columns[0].id]: time,
      [columns[1].id]: group,
      [columns[2].id]: task,
      [columns[3].id]: rowContent
    }
  })
  return {
    title: '四六级考场布置安排',
    columns,
    rows: [
      row('四级考场布置', '第1组\n石楚雯、田泳、黄宇轩', '3120', content),
      row('四级考场布置', '第1组\n石楚雯、田泳、黄宇轩', '3122', content),
      row('四级考场布置', '第1组\n石楚雯、田泳、黄宇轩', '3124', content),
      row('四级考场布置', '第2组\n李佳鑫、邓定达、赵雨希', '3205', content),
      row('四级考场布置', '第2组\n李佳鑫、邓定达、赵雨希', '3206', content),
      row('六级考场布置', '第1组\n石楚雯、田泳、黄宇轩', '3214', content),
      row('六级考场布置', '第1组\n石楚雯、田泳、黄宇轩', '3215', content),
      row('考务室布置', '教师考务室\n杨浩、易云鑫、杨一凡', '教师考务室\n杨浩', '3128 / 3130')
    ],
    merges: []
  }
}

function normalizeWorkConfig(config) {
  const defaultConfig = defaultWorkConfig()
  const sourceColumns = config.columns || []
  const normalized = {
    ...defaultConfig,
    ...config,
    time_slots: (config.time_slots || []).map((slot, index) => ({
      id: slot.id || uniqueId('time'),
      label: slot.label || `时间段${index + 1}`
    })),
    groups: (config.groups || []).map((group, index) => {
      const members = Array.isArray(group.members) ? group.members : splitMembers(group.members || group.membersText || '')
      return {
        id: group.id || uniqueId('group'),
        time_slot_id: group.time_slot_id || config.time_slots?.[0]?.id || '',
        name: group.name || `第${index + 1}组`,
        members,
        membersText: members.join('、'),
        content: group.content || ''
      }
    }),
    tasks: (config.tasks || []).map((task) => ({
      id: task.id || uniqueId('task'),
      group_id: task.group_id || config.groups?.[0]?.id || '',
      target: task.target || '',
      assignee: task.assignee || ''
    })),
    columns: (config.columns || []).map((column, index) => ({
      id: column.id || uniqueId('col'),
      label: column.label ?? `列${index + 1}`,
      width: column.width || 140,
      member_input: Boolean(column.member_input)
    })),
    rows: (config.rows || []).map((row, index) => ({
      id: row.id || uniqueId('row'),
      cells: row.cells || {}
    })),
    merges: (config.merges || []).map((merge, index) => ({
      id: merge.id || uniqueId('merge'),
      row_id: merge.row_id || '',
      column_id: merge.column_id || '',
      rowspan: merge.rowspan || 1,
      colspan: merge.colspan || 1
    }))
  }
  if (!normalized.columns.length) normalized.columns = defaultConfig.columns
  if (!normalized.rows.length) {
    const legacyRoleByLabel = {
      时间段: 'time',
      '组-人员': 'group',
      '负责人/人员': 'person',
      教室号: 'task',
      '任务地点/对象': 'task',
      布置内容: 'content',
      任务内容: 'content',
      备注: 'remark',
      人数: 'people_count'
    }
    normalized.rows = buildWorkRowsFromStructured({
      ...normalized,
      columns: normalized.columns.map((column, index) => ({
        ...column,
        role: sourceColumns[index]?.role || legacyRoleByLabel[column.label]
      }))
    })
  }
  if (!normalized.rows.length) normalized.rows = defaultConfig.rows
  const timeIds = new Set(normalized.time_slots.map((slot) => slot.id))
  const groupIds = new Set(normalized.groups.map((group) => group.id))
  normalized.groups.forEach((group) => {
    if (!timeIds.has(group.time_slot_id)) group.time_slot_id = normalized.time_slots[0]?.id || ''
  })
  normalized.tasks.forEach((task) => {
    if (!groupIds.has(task.group_id)) task.group_id = normalized.groups[0]?.id || ''
  })
  ensureWorkCells(normalized)
  return normalized
}

function splitMembers(value) {
  if (Array.isArray(value)) return value
  return String(value || '')
    .replace(/，/g, ',')
    .replace(/、/g, ',')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
}

function ensureWorkCells(config = workConfig) {
  if (!Array.isArray(config.merges)) config.merges = []
  config.rows.forEach((row) => {
    if (!row.cells) row.cells = {}
    config.columns.forEach((column) => {
      if (row.cells[column.id] === undefined) row.cells[column.id] = ''
    })
  })
}

function workCellRange(merge) {
  const row = workConfig.rows.findIndex((item) => item.id === merge.row_id)
  const column = workConfig.columns.findIndex((item) => item.id === merge.column_id)
  return {
    startRow: row,
    endRow: row + Number(merge.rowspan || 1) - 1,
    startColumn: column,
    endColumn: column + Number(merge.colspan || 1) - 1
  }
}

function workMergeAt(rowIndex, columnIndex) {
  return (workConfig.merges || []).find((merge) => {
    const range = workCellRange(merge)
    return rowIndex >= range.startRow &&
      rowIndex <= range.endRow &&
      columnIndex >= range.startColumn &&
      columnIndex <= range.endColumn
  })
}

function isWorkCellCovered(rowIndex, columnIndex) {
  const merge = workMergeAt(rowIndex, columnIndex)
  if (!merge) return false
  const range = workCellRange(merge)
  return rowIndex !== range.startRow || columnIndex !== range.startColumn
}

function workCellSpan(rowIndex, columnIndex) {
  const merge = workMergeAt(rowIndex, columnIndex)
  if (!merge) return { rowspan: 1, colspan: 1, merged: false }
  const range = workCellRange(merge)
  if (rowIndex !== range.startRow || columnIndex !== range.startColumn) {
    return { rowspan: 1, colspan: 1, merged: true }
  }
  return {
    rowspan: Number(merge.rowspan || 1),
    colspan: Number(merge.colspan || 1),
    merged: true
  }
}

function isWorkCellSelected(rowIndex, columnIndex) {
  if (!workSelection.start || !workSelection.end) return false
  const startRow = Math.min(workSelection.start.row, workSelection.end.row)
  const endRow = Math.max(workSelection.start.row, workSelection.end.row)
  const startColumn = Math.min(workSelection.start.column, workSelection.end.column)
  const endColumn = Math.max(workSelection.start.column, workSelection.end.column)
  return rowIndex >= startRow && rowIndex <= endRow && columnIndex >= startColumn && columnIndex <= endColumn
}

function startWorkSelection(rowIndex, columnIndex) {
  workSelection.dragging = true
  workSelection.start = { row: rowIndex, column: columnIndex }
  workSelection.end = { row: rowIndex, column: columnIndex }
}

function extendWorkSelection(rowIndex, columnIndex) {
  if (!workSelection.dragging) return
  workSelection.end = { row: rowIndex, column: columnIndex }
}

function finishWorkSelection() {
  workSelection.dragging = false
}

function mergeOverlaps(range, merge) {
  const current = workCellRange(merge)
  return !(
    current.endRow < range.startRow ||
    current.startRow > range.endRow ||
    current.endColumn < range.startColumn ||
    current.startColumn > range.endColumn
  )
}

function mergeSelectedWorkCells() {
  const range = workSelectionRange.value
  if (!range) return
  if ((workConfig.merges || []).some((merge) => mergeOverlaps(range, merge))) {
    ElMessage.warning('选区包含已合并单元格，请先取消合并')
    return
  }
  const topRow = workConfig.rows[range.startRow]
  const leftColumn = workConfig.columns[range.startColumn]
  const values = []
  for (let rowIndex = range.startRow; rowIndex <= range.endRow; rowIndex += 1) {
    for (let columnIndex = range.startColumn; columnIndex <= range.endColumn; columnIndex += 1) {
      const row = workConfig.rows[rowIndex]
      const column = workConfig.columns[columnIndex]
      const value = row.cells[column.id]
      if (String(value || '').trim()) values.push(value)
      if (rowIndex !== range.startRow || columnIndex !== range.startColumn) row.cells[column.id] = ''
    }
  }
  topRow.cells[leftColumn.id] = values.join('\n')
  workConfig.merges.push({
    id: uniqueId('merge'),
    row_id: topRow.id,
    column_id: leftColumn.id,
    rowspan: range.endRow - range.startRow + 1,
    colspan: range.endColumn - range.startColumn + 1
  })
  ElMessage.success('已合并选中单元格')
}

function unmergeSelectedWorkCell() {
  const merge = selectedWorkMerge.value
  if (!merge) return
  workConfig.merges = workConfig.merges.filter((item) => item.id !== merge.id)
  ElMessage.success('已取消合并')
}

function pruneWorkMerges() {
  const rowIds = new Set(workConfig.rows.map((row) => row.id))
  const columnIds = new Set(workConfig.columns.map((column) => column.id))
  workConfig.merges = (workConfig.merges || []).filter((merge) => rowIds.has(merge.row_id) && columnIds.has(merge.column_id))
}

function buildWorkRowsFromStructured(config = workConfig) {
  if (!config.tasks?.length) return []
  const timeSlots = new Map(config.time_slots.map((slot) => [slot.id, slot]))
  const groups = new Map(config.groups.map((group) => [group.id, group]))
  const rows = []
  config.tasks.forEach((task) => {
    const group = groups.get(task.group_id)
    if (!group) return
    const slot = timeSlots.get(group.time_slot_id)
    const cells = {}
    config.columns.forEach((column) => {
      if (column.role === 'time') cells[column.id] = slot?.label || ''
      else if (column.role === 'group') cells[column.id] = `${group.name || ''}\n${(group.members || []).join('、')}`.trim()
      else if (column.role === 'person') cells[column.id] = task.assignee || ''
      else if (column.role === 'task') cells[column.id] = task.target || ''
      else if (column.role === 'content') cells[column.id] = group.content || ''
      else if (column.role === 'people_count') cells[column.id] = String((group.members || []).length || 1)
      else cells[column.id] = ''
    })
    rows.push({ id: uniqueId('row'), cells })
  })
  return rows
}

function addWorkColumn() {
  const column = {
    id: uniqueId('col'),
    label: '',
    width: 140,
    member_input: false
  }
  workConfig.columns.push(column)
  ensureWorkCells()
}

function addWorkMemberInputColumn() {
  const column = {
    id: uniqueId('col'),
    label: '成员填写/上传',
    width: 180,
    member_input: true
  }
  workConfig.columns.push(column)
  ensureWorkCells()
}

function removeWorkColumn(index) {
  if (workConfig.columns.length <= 1) {
    ElMessage.warning('请至少保留一列')
    return
  }
  const [removed] = workConfig.columns.splice(index, 1)
  if (removed) {
    workConfig.rows.forEach((row) => {
      delete row.cells?.[removed.id]
    })
  }
  pruneWorkMerges()
}

function addWorkRow() {
  const row = { id: uniqueId('row'), cells: {} }
  workConfig.columns.forEach((column) => {
    row.cells[column.id] = ''
  })
  workConfig.rows.push(row)
}

function removeWorkRow(index) {
  if (workConfig.rows.length <= 1) {
    ElMessage.warning('请至少保留一行')
    return
  }
  workConfig.rows.splice(index, 1)
  pruneWorkMerges()
}

function workConfigPayload() {
  ensureWorkCells()
  return {
    title: workConfig.title,
    columns: workConfig.columns.map(({ id, label, width, member_input }) => ({ id, label, width, member_input: Boolean(member_input) })),
    rows: workConfig.rows.map((row) => ({
      id: row.id,
      cells: { ...row.cells }
    })),
    merges: (workConfig.merges || []).map(({ id, row_id, column_id, rowspan, colspan }) => ({
      id,
      row_id,
      column_id,
      rowspan,
      colspan
    }))
  }
}

function resetWorkConfig() {
  resetWorkConfigState(defaultWorkConfig())
}

async function saveWorkConfig() {
  if (!workConfig.columns.length || !workConfig.rows.length) {
    ElMessage.warning('请至少保留一列和一行')
    return
  }
  workSaving.value = true
  try {
    await api.updateWorkConfig(current.value.id, workConfigPayload())
    ElMessage.success('工作模板已保存')
    await load()
  } finally {
    workSaving.value = false
  }
}

async function openDetail(row) {
  current.value = row
  detailVisible.value = true
  await loadDetail()
}

async function loadDetail() {
  if (!current.value?.id) return
  items.value = current.value.template_type === 'work' ? await api.listTemplateItems(current.value.id) : []
  checkItems.value = current.value.template_type === 'inspection' ? await api.listCheckItems(current.value.id) : []
}

function openItem(row = null) {
  reset(itemForm, row || {
    item_name: '',
    date: '',
    weekday: 1,
    time_slot: '',
    start_section: 1,
    end_section: 2,
    location_name: '',
    need_people: 1,
    required_task_type: '',
    remark: '',
    sort_order: 0
  })
  itemVisible.value = true
}

async function saveItem() {
  if (itemForm.id) await api.updateTemplateItem(itemForm.id, itemForm)
  else await api.createTemplateItem(current.value.id, itemForm)
  ElMessage.success('任务项已保存')
  itemVisible.value = false
  loadDetail()
}

async function deleteItem(row) {
  await ElMessageBox.confirm('确认删除该任务项？', '提示')
  await api.deleteTemplateItem(row.id)
  ElMessage.success('删除成功')
  loadDetail()
}

function openCheckItem(row = null) {
  const data = row ? normalizeCheckForm(row) : {
    item_name: '',
    item_type: 'option',
    options: '正常,不正常',
    required: true,
    default_value: '正常',
    remark: '',
    sort_order: 0
  }
  reset(checkForm, data)
  checkVisible.value = true
}

function normalizeCheckForm(row) {
  const optionTypes = ['normal_abnormal', 'yes_no', 'radio', 'checkbox']
  const itemType = optionTypes.includes(row.item_type) ? 'option' : (row.item_type || 'text')
  const options = row.options || (
    row.item_type === 'normal_abnormal' ? '正常,不正常' :
      row.item_type === 'yes_no' ? '是,否' :
        ''
  )
  return { ...row, item_type: itemType, options }
}

function syncCheckTypeDefaults() {
  if (checkForm.item_type === 'option' && !checkForm.options) {
    checkForm.options = '正常,不正常'
    checkForm.default_value = checkForm.default_value || '正常'
  }
  if (checkForm.item_type !== 'option') {
    checkForm.options = ''
  }
}

async function saveCheckItem() {
  syncCheckTypeDefaults()
  if (checkForm.id) await api.updateCheckItem(checkForm.id, checkForm)
  else await api.createCheckItem(current.value.id, checkForm)
  ElMessage.success('检查项已保存')
  checkVisible.value = false
  loadDetail()
}

async function deleteCheckItem(row) {
  await ElMessageBox.confirm('确认删除该检查项？', '提示')
  await api.deleteCheckItem(row.id)
  ElMessage.success('删除成功')
  loadDetail()
}

async function remove(row) {
  await api.deleteTemplate(row.id)
  ElMessage.success('删除成功')
  load()
}

onMounted(load)
</script>

<style scoped>
.template-tabs {
  margin-bottom: 14px;
}

.detail-section {
  margin-top: 16px;
}

.duty-designer {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.work-designer {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.designer-head {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 14px;
  background: #fff;
}

.designer-fields {
  display: grid;
  grid-template-columns: repeat(4, minmax(160px, 1fr));
  gap: 10px;
  align-items: center;
}

.designer-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 12px;
}

.designer-grid {
  display: grid;
  grid-template-columns: minmax(440px, 0.9fr) minmax(560px, 1.1fr);
  gap: 16px;
  align-items: start;
}

.config-panel,
.table-editor {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 14px;
  background: #fff;
}

.section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.row-title {
  margin-top: 16px;
}

.duty-table-wrap {
  overflow: auto;
}

.edit-duty-table {
  min-width: 760px;
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

.edit-duty-table th,
.edit-duty-table td {
  border: 1px solid #111827;
  padding: 8px;
  text-align: center;
  vertical-align: middle;
  background: #fff;
}

.edit-title {
  font-size: 20px;
  line-height: 1.3;
}

.group-cell {
  width: 72px;
}

.slot-cell {
  width: 110px;
}

.work-grid {
  grid-template-columns: 1fr;
}

.work-preview-table {
  table-layout: auto;
}

.work-preview-table th,
.work-preview-table td {
  min-width: 120px;
}

.work-group-cell {
  min-width: 180px;
  white-space: pre-line;
}

.work-content-cell {
  min-width: 320px;
  text-align: left !important;
  white-space: pre-line;
  line-height: 1.6;
}

.work-selected-cell {
  box-shadow: inset 0 0 0 2px #409eff;
  background: #ecf5ff !important;
}

.work-merged-cell {
  background: #f8fafc !important;
}

@media (max-width: 1100px) {
  .designer-fields,
  .designer-grid {
    grid-template-columns: 1fr;
  }
}
</style>
