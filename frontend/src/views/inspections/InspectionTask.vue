<template>
  <div class="page">
    <div class="panel">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="巡检任务名称">
            <el-input v-model="form.task_name" />
          </el-form-item>
          <el-form-item label="巡检模板">
            <el-select v-model="form.template_id" filterable style="width: 100%">
              <el-option v-for="item in templates" :key="item.id" :label="item.template_name" :value="item.id" />
            </el-select>
          </el-form-item>
        </div>

        <div class="participant-box">
          <div class="participant-head">
            <div>
              <strong>参与成员</strong>
              <span class="muted">巡检也支持按部门、按小组、指定人员三种添加方式。</span>
            </div>
            <el-radio-group v-model="form.selection_type">
              <el-radio-button label="category">按部门</el-radio-button>
              <el-radio-button label="group">按小组</el-radio-button>
              <el-radio-button label="manual">指定人员</el-radio-button>
            </el-radio-group>
          </div>

          <div class="form-grid">
            <el-form-item v-if="form.selection_type === 'category'" label="选择部门/人员类别">
              <el-select v-model="form.category_id" filterable style="width: 100%">
                <el-option v-for="item in categories" :key="item.id" :label="item.category_name" :value="item.id" />
              </el-select>
            </el-form-item>
            <el-form-item v-if="form.selection_type === 'group'" label="选择小组">
              <el-select v-model="form.group_id" filterable style="width: 100%">
                <el-option
                  v-for="item in groups"
                  :key="item.id"
                  :label="`${item.group_name}（${item.member_count || 0}人）`"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item v-if="form.selection_type === 'manual'" label="指定巡检人员">
              <el-select v-model="form.person_ids" multiple filterable collapse-tags collapse-tags-tooltip style="width: 100%">
                <el-option
                  v-for="item in enabledPersons"
                  :key="item.id"
                  :label="personOptionLabel(item)"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
          </div>

          <div class="candidate-card">
            <div class="candidate-head">
              <strong>{{ candidateSummary }}</strong>
              <span class="muted">生成后会按下方顺序先排完一个人，再排下一个人。</span>
            </div>
            <div v-if="candidatePersons.length" class="candidate-tags">
              <el-tag v-for="item in candidatePersons.slice(0, 18)" :key="item.id" type="info">
                {{ item.name }} / {{ (item.task_types || []).join('、') || '未设置任务类型' }}
              </el-tag>
              <el-tag v-if="candidatePersons.length > 18" type="info">
                还有 {{ candidatePersons.length - 18 }} 人
              </el-tag>
            </div>
            <div v-if="orderedCandidatePersons.length" class="order-box">
              <div class="order-head">
                <strong>手动排班顺序</strong>
                <div class="order-actions">
                  <el-button size="small" @click="resetPersonOrder">按当前候选人员重置</el-button>
                </div>
              </div>
              <div class="order-list">
                <div v-for="(person, index) in orderedCandidatePersons" :key="person.id" class="order-row">
                  <span class="order-index">{{ index + 1 }}</span>
                  <span class="order-name">{{ personOptionLabel(person) }}</span>
                  <div class="order-buttons">
                    <el-button size="small" link :disabled="index === 0" @click="movePersonOrder(index, -1)">上移</el-button>
                    <el-button size="small" link :disabled="index === orderedCandidatePersons.length - 1" @click="movePersonOrder(index, 1)">下移</el-button>
                    <el-button size="small" link :disabled="index === 0" @click="movePersonToEdge(index, 0)">置顶</el-button>
                    <el-button size="small" link :disabled="index === orderedCandidatePersons.length - 1" @click="movePersonToEdge(index, orderedCandidatePersons.length - 1)">置底</el-button>
                  </div>
                </div>
              </div>
            </div>
            <el-alert
              v-else
              type="warning"
              show-icon
              :closable="false"
              title="当前条件下没有识别到巡检人员，请切换部门/小组，或指定人员。"
            />
          </div>
        </div>

        <div class="section-title">巡检地点范围</div>
        <div class="form-grid">
          <el-form-item label="指定检查地点">
            <el-select
              v-model="form.location_ids"
              multiple
              filterable
              collapse-tags
              collapse-tags-tooltip
              placeholder="不选择则使用全部启用检查地点"
              style="width: 100%"
            >
              <el-option
                v-for="item in enabledLocations"
                :key="item.id"
                :label="locationOptionLabel(item)"
                :value="item.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="教学楼">
            <el-input v-model="form.building" placeholder="例如：二教" />
          </el-form-item>
          <el-form-item label="楼层">
            <el-input v-model="form.floor" />
          </el-form-item>
          <el-form-item label="地点类型">
            <el-input v-model="form.location_type" placeholder="教室 / 机房" />
          </el-form-item>
        </div>
        <div class="location-summary">
          <span class="muted">
            将发布到 {{ targetLocations.length }} 个检查地点；不指定地点时，使用“检查地点”页面中全部启用地点。
          </span>
          <el-button size="small" @click="form.location_ids = []">使用全部地点</el-button>
        </div>

        <el-button type="primary" :loading="loading" @click="generate">生成巡检任务</el-button>
      </el-form>
    </div>

    <div v-if="assignments.length" class="panel list-panel">
      <div class="toolbar">
        <strong>本次生成分配结果</strong>
        <span class="muted">共 {{ assignments.length }} 个地点</span>
      </div>
      <el-table :data="assignments" border stripe>
        <el-table-column prop="location_name" label="地点" />
        <el-table-column prop="person_name" label="巡检人员" />
        <el-table-column prop="status" label="状态" />
      </el-table>
    </div>

    <div class="panel list-panel">
      <div class="toolbar">
        <strong>巡检任务</strong>
        <el-button @click="load">刷新</el-button>
      </div>
      <el-table :data="tasks" border stripe>
        <el-table-column prop="task_name" label="任务名称" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="isTaskOpen(row) ? 'success' : 'info'">{{ isTaskOpen(row) ? '开启' : '关闭' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button v-if="isTaskOpen(row)" link type="warning" @click="toggleTask(row, false)">关闭</el-button>
            <el-button v-else link type="success" @click="toggleTask(row, true)">开启</el-button>
            <el-button link type="danger" @click="removeTask(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api'

const loading = ref(false)
const templates = ref([])
const categories = ref([])
const groups = ref([])
const persons = ref([])
const locations = ref([])
const groupMembers = ref([])
const tasks = ref([])
const assignments = ref([])

const form = reactive({
  task_name: '教室设备巡检',
  template_id: null,
  selection_type: 'category',
  category_id: null,
  group_id: null,
  person_ids: [],
  person_order_ids: [],
  location_ids: [],
  building: '',
  floor: '',
  location_type: ''
})

const enabledPersons = computed(() => persons.value.filter((item) => item.status === 'enabled'))
const enabledLocations = computed(() => locations.value.filter((item) => item.status === 'enabled'))

const candidatePersons = computed(() => {
  if (form.selection_type === 'category') {
    return enabledPersons.value.filter((item) => !form.category_id || item.category_id === form.category_id)
  }
  if (form.selection_type === 'manual') {
    const selected = new Set(form.person_ids || [])
    return enabledPersons.value.filter((item) => selected.has(item.id))
  }
  if (form.selection_type === 'group') {
    const memberIds = new Set(groupMembers.value.map((item) => item.person_id))
    return enabledPersons.value.filter((item) => memberIds.has(item.id))
  }
  return enabledPersons.value
})

const candidateSummary = computed(() => {
  if (form.selection_type === 'category') {
    const category = categories.value.find((item) => item.id === form.category_id)
    return `已识别巡检人员 ${candidatePersons.value.length} 人（${category?.category_name || '全部部门'}）`
  }
  if (form.selection_type === 'group') {
    const group = groups.value.find((item) => item.id === form.group_id)
    return `已识别巡检人员 ${candidatePersons.value.length} 人（${group?.group_name || '未选择小组'}）`
  }
  return `已识别巡检人员 ${candidatePersons.value.length} 人（指定人员）`
})

const targetLocations = computed(() => {
  const selectedIds = new Set(form.location_ids || [])
  return enabledLocations.value.filter((location) => {
    const matchSelected = !selectedIds.size || selectedIds.has(location.id)
    const matchBuilding = !form.building || location.building === form.building
    const matchFloor = !form.floor || location.floor === form.floor
    const matchType = !form.location_type || location.location_type === form.location_type
    return matchSelected && matchBuilding && matchFloor && matchType
  })
})
const orderedCandidatePersons = computed(() => {
  const map = new Map(candidatePersons.value.map((person) => [person.id, person]))
  const ordered = []
  ;(form.person_order_ids || []).forEach((id) => {
    const person = map.get(id)
    if (person) {
      ordered.push(person)
      map.delete(id)
    }
  })
  return [...ordered, ...map.values()]
})

function personOptionLabel(person) {
  const category = person.category_name || ''
  const phone = person.phone || ''
  return `${person.name}${category ? ` / ${category}` : ''}${phone ? ` / ${phone}` : ''}`
}

function locationOptionLabel(location) {
  return [location.location_name, location.building, location.floor, location.location_type]
    .filter(Boolean)
    .join(' / ')
}

function selectDefaultCategory() {
  const categoryWithPeople = categories.value.find((category) =>
    persons.value.some((person) => person.status === 'enabled' && person.category_id === category.id)
  )
  form.category_id = categoryWithPeople?.id || categories.value[0]?.id || null
}

function syncPersonOrder() {
  const ids = candidatePersons.value.map((person) => person.id)
  const idSet = new Set(ids)
  const kept = form.person_order_ids.filter((id) => idSet.has(id))
  ids.forEach((id) => {
    if (!kept.includes(id)) kept.push(id)
  })
  form.person_order_ids = kept
}

function resetPersonOrder() {
  form.person_order_ids = candidatePersons.value.map((person) => person.id)
}

function movePersonOrder(index, offset) {
  const ids = orderedCandidatePersons.value.map((person) => person.id)
  const target = index + offset
  if (target < 0 || target >= ids.length) return
  const temp = ids[index]
  ids[index] = ids[target]
  ids[target] = temp
  form.person_order_ids = ids
}

function movePersonToEdge(index, target) {
  const ids = orderedCandidatePersons.value.map((person) => person.id)
  const [id] = ids.splice(index, 1)
  ids.splice(target, 0, id)
  form.person_order_ids = ids
}

async function loadGroupMembers(groupId) {
  groupMembers.value = []
  if (!groupId) return
  groupMembers.value = await api.listGroupMembers(groupId)
}

watch(
  () => form.group_id,
  (groupId) => {
    if (form.selection_type === 'group') loadGroupMembers(groupId)
  }
)

watch(
  () => form.selection_type,
  (type) => {
    if (type === 'group') loadGroupMembers(form.group_id)
  }
)

watch(
  candidatePersons,
  () => syncPersonOrder(),
  { immediate: true }
)

async function generate() {
  if (!form.template_id) {
    ElMessage.warning('请选择巡检模板')
    return
  }
  if (form.selection_type === 'group') {
    await loadGroupMembers(form.group_id)
  }
  if (!candidatePersons.value.length) {
    ElMessage.warning('当前条件下没有识别到巡检人员，请调整部门、小组或指定人员。')
    return
  }
  if (!targetLocations.value.length) {
    ElMessage.warning('没有可用检查地点，请先到“检查地点”页面维护地点，或调整地点筛选。')
    return
  }

  loading.value = true
  try {
    const data = await api.generateInspection({ ...form })
    assignments.value = data.assignments || []
    ElMessage.success('生成成功')
    load()
  } finally {
    loading.value = false
  }
}

async function load() {
  tasks.value = await api.listInspections()
}

async function removeTask(row) {
  await ElMessageBox.confirm(
    `确定删除巡检任务“${row.task_name}”吗？删除后该任务的分配、提交结果和异常记录也会一起删除。`,
    '删除巡检任务',
    { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
  )
  await api.deleteInspection(row.id)
  ElMessage.success('删除成功')
  assignments.value = []
  await load()
}

function isTaskOpen(row) {
  return ['open', 'generated'].includes(row.status)
}

async function toggleTask(row, open) {
  if (!open) {
    await ElMessageBox.confirm(
      `确定关闭巡检任务“${row.task_name}”吗？关闭后成员不能记录或修改。`,
      '关闭巡检任务',
      { type: 'warning', confirmButtonText: '关闭', cancelButtonText: '取消' }
    )
    await api.closeInspection(row.id)
    ElMessage.success('已关闭')
  } else {
    await api.openInspection(row.id)
    ElMessage.success('已开启')
  }
  await load()
}

onMounted(async () => {
  templates.value = (await api.listTemplates({ template_type: 'inspection', page_size: 100 })).items || []
  categories.value = (await api.listCategories({ page_size: 100 })).items || []
  groups.value = (await api.listGroups({ page_size: 200 })).items || []
  persons.value = (await api.listPersons({ page_size: 500 })).items || []
  locations.value = (await api.listLocations({ page_size: 2000 })).items || []
  form.template_id = templates.value[0]?.id || null
  selectDefaultCategory()
  form.group_id = groups.value[0]?.id || null
  await loadGroupMembers(form.group_id)
  load()
})
</script>

<style scoped>
.list-panel {
  margin-top: 16px;
}

.participant-box,
.candidate-card {
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  margin-bottom: 16px;
  padding: 12px;
}

.participant-head,
.candidate-head {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: space-between;
  margin-bottom: 10px;
}

.candidate-card {
  background: #fff;
  margin-bottom: 0;
}

.candidate-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.order-box {
  border-top: 1px solid #e5e7eb;
  margin-top: 12px;
  padding-top: 12px;
}

.order-head,
.order-row {
  align-items: center;
  display: flex;
  gap: 10px;
}

.order-head {
  justify-content: space-between;
  margin-bottom: 8px;
}

.order-list {
  display: grid;
  gap: 8px;
}

.order-row {
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 8px 10px;
}

.order-index {
  align-items: center;
  background: #409eff;
  border-radius: 999px;
  color: #fff;
  display: inline-flex;
  flex: 0 0 auto;
  font-size: 12px;
  font-weight: 700;
  height: 24px;
  justify-content: center;
  width: 24px;
}

.order-name {
  flex: 1;
  min-width: 0;
}

.order-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  justify-content: flex-end;
}

.section-title {
  color: #111827;
  font-weight: 700;
  margin: 6px 0 12px;
}

.location-summary {
  align-items: center;
  display: flex;
  gap: 10px;
  justify-content: space-between;
  margin: -4px 0 14px;
}

@media (max-width: 768px) {
  .toolbar,
  .toolbar-left,
  .toolbar-right,
  .participant-head,
  .candidate-head {
    align-items: stretch;
    flex-direction: column;
  }

  .location-summary {
    align-items: stretch;
    flex-direction: column;
  }

  .order-row {
    align-items: stretch;
    flex-direction: column;
  }

  .order-buttons {
    justify-content: flex-start;
  }
}
</style>
