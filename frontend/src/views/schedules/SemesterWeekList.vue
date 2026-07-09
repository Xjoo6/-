<template>
  <div class="page">
    <div class="toolbar">
      <div class="toolbar-left">
        <el-input v-model="query.keyword" clearable placeholder="搜索学期" style="width: 220px" @keyup.enter="load" />
        <el-select v-model="query.status" clearable placeholder="周次状态" style="width: 140px" @change="load">
          <el-option label="启用" value="enabled" />
          <el-option label="停用" value="disabled" />
        </el-select>
        <el-button @click="load">搜索</el-button>
      </div>
      <div class="toolbar-right">
        <el-button :disabled="!selectedSemester" @click="exportCurrentPeriod">导出当前学期汇总表</el-button>
        <el-button type="primary" @click="openPeriodCreate">新增一期</el-button>
      </div>
    </div>

    <div class="panel">
      <el-table :data="periods" border stripe>
        <el-table-column prop="semester" label="学年学期" min-width="150" />
        <el-table-column label="周次" width="130">
          <template #default="{ row }">{{ row.enabled_week_count || 0 }} / {{ row.week_count || 0 }} 周</template>
        </el-table-column>
        <el-table-column label="日期范围" min-width="190">
          <template #default="{ row }">{{ row.start_date || '-' }} ~ {{ row.end_date || '-' }}</template>
        </el-table-column>
        <el-table-column label="当前周" width="110">
          <template #default="{ row }">
            <el-tag v-if="row.is_current" type="success">第{{ row.current_week_no }}周</el-tag>
            <span v-else class="muted">未设置</span>
          </template>
        </el-table-column>
        <el-table-column prop="schedule_task_count" label="排班任务" width="100" />
        <el-table-column prop="published_task_count" label="已发布" width="90" />
        <el-table-column prop="class_schedule_count" label="课表记录" width="100" />
        <el-table-column label="异常" width="120">
          <template #default="{ row }">
            <span>{{ row.conflict_count || 0 }} 冲突 / {{ row.vacant_count || 0 }} 空缺</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="310" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openPeriod(row)">进入</el-button>
            <el-button link type="success" @click="selectPeriod(row)">选中学期</el-button>
            <el-button link type="success" @click="openPeriodBatch(row)">生成周次</el-button>
            <el-button link type="danger" @click="deletePeriod(row)">删除学期</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-drawer v-model="detailVisible" :title="`${currentPeriod?.semester || ''} 学期详情`" size="88%">
      <div v-if="currentPeriod" class="period-detail">
        <div class="summary-grid">
          <div class="summary-item">
            <span>周次</span>
            <strong>{{ summary.period?.enabled_week_count || 0 }} / {{ summary.period?.week_count || 0 }}</strong>
          </div>
          <div class="summary-item">
            <span>排班任务</span>
            <strong>{{ summary.period?.schedule_task_count || 0 }}</strong>
          </div>
          <div class="summary-item">
            <span>已发布</span>
            <strong>{{ summary.period?.published_task_count || 0 }}</strong>
          </div>
          <div class="summary-item">
            <span>课表记录</span>
            <strong>{{ summary.period?.class_schedule_count || 0 }}</strong>
          </div>
          <div class="summary-item">
            <span>冲突 / 空缺</span>
            <strong>{{ summary.period?.conflict_count || 0 }} / {{ summary.period?.vacant_count || 0 }}</strong>
          </div>
        </div>

        <div class="toolbar detail-toolbar">
          <div>
            <strong>周次明细</strong>
            <span class="muted">排班时会使用这里维护的周次日期</span>
          </div>
          <div class="toolbar-right">
            <el-button @click="exportCurrentPeriod">导出汇总表</el-button>
            <el-button type="success" plain @click="selectPeriod(currentPeriod)">选中该学期</el-button>
            <el-button @click="openWeekCreate">新增单周</el-button>
            <el-button type="primary" @click="openPeriodBatch(currentPeriod)">生成/补齐周次</el-button>
          </div>
        </div>

        <el-table :data="summary.weeks || []" border stripe>
          <el-table-column label="周次" width="90">
            <template #default="{ row }">第{{ row.week_no }}周</template>
          </el-table-column>
          <el-table-column label="日期范围" min-width="190">
            <template #default="{ row }">{{ row.start_date }} ~ {{ row.end_date }}</template>
          </el-table-column>
          <el-table-column label="当前周" width="90">
            <template #default="{ row }"><el-tag v-if="row.is_current" type="success">当前</el-tag></template>
          </el-table-column>
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="row.status === 'enabled' ? 'success' : 'info'">
                {{ row.status === 'enabled' ? '启用' : '停用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="class_schedule_count" label="课表" width="80" />
          <el-table-column prop="schedule_task_count" label="排班" width="80" />
          <el-table-column label="冲突/空缺" width="110">
            <template #default="{ row }">{{ row.conflict_count || 0 }} / {{ row.vacant_count || 0 }}</template>
          </el-table-column>
          <el-table-column prop="remark" label="备注" min-width="140" />
          <el-table-column label="操作" width="270" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="goSchedule(row)">去排班</el-button>
              <el-button link type="success" @click="setCurrent(row)">设当前</el-button>
              <el-button link type="primary" @click="openWeekEdit(row)">编辑</el-button>
              <el-popconfirm title="确认删除该周次？" @confirm="remove(row)">
                <template #reference>
                  <el-button link type="danger">删除</el-button>
                </template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>

        <div class="toolbar detail-toolbar">
          <strong>本期排班任务</strong>
        </div>
        <el-table :data="summary.tasks || []" border stripe>
          <el-table-column prop="task_name" label="任务名称" min-width="180" />
          <el-table-column label="周次" width="90">
            <template #default="{ row }">第{{ row.week_no || '-' }}周</template>
          </el-table-column>
          <el-table-column prop="task_type" label="类型" width="90" />
          <el-table-column prop="schedule_mode" label="方式" width="100" />
          <el-table-column prop="status" label="状态" width="100" />
          <el-table-column prop="created_at" label="创建时间" min-width="160" />
        </el-table>
      </div>
    </el-drawer>

    <el-dialog v-model="weekVisible" :title="editing?.id ? '编辑周次' : '新增单周'" width="640px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="学年学期">
            <el-input v-model="form.semester" :disabled="Boolean(currentPeriod)" />
          </el-form-item>
          <el-form-item label="周次">
            <el-input-number v-model="form.week_no" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="开始日期">
            <el-date-picker v-model="form.start_date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
          <el-form-item label="结束日期">
            <el-date-picker v-model="form.end_date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="form.status" style="width: 100%">
              <el-option label="启用" value="enabled" />
              <el-option label="停用" value="disabled" />
            </el-select>
          </el-form-item>
          <el-form-item label="当前周">
            <el-switch v-model="form.is_current" active-text="是" inactive-text="否" />
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model="form.remark" type="textarea" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="weekVisible = false">取消</el-button>
        <el-button type="primary" @click="saveWeek">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchVisible" :title="batchTitle" width="560px">
      <el-alert title="填写第一周周一日期后，系统会按 7 天一周自动生成周次；已存在的周次不会重复创建。" type="info" show-icon :closable="false" style="margin-bottom: 14px" />
      <el-form label-position="top">
        <el-form-item label="学年学期">
          <el-input v-model="batchForm.semester" placeholder="例如 2026-2027-1" />
        </el-form-item>
        <el-form-item label="第一周周一日期">
          <el-date-picker v-model="batchForm.first_monday" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="生成周数">
          <el-input-number v-model="batchForm.week_count" :min="1" :max="30" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchVisible = false">取消</el-button>
        <el-button type="primary" @click="submitBatch">生成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api'
import { downloadFile } from '../../utils/download'

const router = useRouter()
const periods = ref([])
const summary = ref({ period: null, weeks: [], tasks: [] })
const detailVisible = ref(false)
const weekVisible = ref(false)
const batchVisible = ref(false)
const editing = ref(null)
const currentPeriod = ref(null)
const selectedSemester = ref(localStorage.getItem('selected_semester') || '')
const query = reactive({ keyword: '', status: '' })
const form = reactive({})
const batchForm = reactive({ semester: '', first_monday: '', week_count: 20 })
const batchTitle = computed(() => batchForm.semester ? `${batchForm.semester} 生成周次` : '新增一期')

function resetForm(row = {}) {
  Object.keys(form).forEach((key) => delete form[key])
  Object.assign(form, {
    semester: row.semester || currentPeriod.value?.semester || '',
    week_no: row.week_no || nextWeekNo(),
    start_date: row.start_date || '',
    end_date: row.end_date || '',
    is_current: Boolean(row.is_current),
    status: row.status || 'enabled',
    remark: row.remark || ''
  })
}

function nextWeekNo() {
  const weeks = summary.value.weeks || []
  if (!weeks.length) return 1
  return Math.max(...weeks.map((item) => Number(item.week_no || 0))) + 1
}

async function load() {
  periods.value = await api.listSemesterPeriods(query)
  if (currentPeriod.value) {
    const fresh = periods.value.find((item) => item.semester === currentPeriod.value.semester)
    if (fresh) currentPeriod.value = fresh
  }
}

async function loadSummary(semester = currentPeriod.value?.semester) {
  if (!semester) return
  summary.value = await api.semesterPeriodSummary({ semester })
}

async function openPeriod(row) {
  currentPeriod.value = row
  detailVisible.value = true
  await loadSummary(row.semester)
}

function selectPeriod(row) {
  if (!row?.semester) return
  selectedSemester.value = row.semester
  localStorage.setItem('selected_semester', row.semester)
  ElMessage.success(`已选中学期：${row.semester}`)
}

function openPeriodCreate() {
  Object.assign(batchForm, { semester: '', first_monday: '', week_count: 20 })
  batchVisible.value = true
}

function openPeriodBatch(row) {
  currentPeriod.value = row
  Object.assign(batchForm, { semester: row.semester, first_monday: row.start_date || '', week_count: row.week_count || 20 })
  batchVisible.value = true
}

function openWeekCreate() {
  editing.value = null
  resetForm()
  weekVisible.value = true
}

function openWeekEdit(row) {
  editing.value = row
  resetForm(row)
  weekVisible.value = true
}

async function saveWeek() {
  if (editing.value?.id) await api.updateSemesterWeek(editing.value.id, form)
  else await api.createSemesterWeek(form)
  ElMessage.success('保存成功')
  weekVisible.value = false
  await load()
  await loadSummary()
}

async function remove(row) {
  await api.deleteSemesterWeek(row.id)
  ElMessage.success('删除成功')
  await load()
  await loadSummary()
}

async function setCurrent(row) {
  await api.setCurrentWeek(row.id)
  ElMessage.success('已设置为当前周')
  await load()
  await loadSummary(row.semester)
}

async function submitBatch() {
  await api.batchGenerateWeeks(batchForm)
  ElMessage.success('周次生成成功')
  batchVisible.value = false
  await load()
  if (batchForm.semester) {
    const period = periods.value.find((item) => item.semester === batchForm.semester)
    if (period) {
      currentPeriod.value = period
      detailVisible.value = true
      await loadSummary(period.semester)
    }
  }
}

function goSchedule(row) {
  localStorage.setItem('selected_semester', row.semester)
  router.push({ path: '/schedule-generate', query: { week_id: row.id } })
}

async function deletePeriod(row) {
  await ElMessageBox.confirm(
    `确认删除“${row.semester}”下的全部周次？已有排班和课表记录不会删除，但该学期周次入口会被移除。`,
    '删除学期',
    { type: 'warning' }
  )
  const data = await api.deleteSemesterPeriod({ semester: row.semester })
  ElMessage.success(`已删除 ${data.deleted || 0} 个周次`)
  if (selectedSemester.value === row.semester) {
    selectedSemester.value = ''
    localStorage.removeItem('selected_semester')
  }
  if (currentPeriod.value?.semester === row.semester) {
    currentPeriod.value = null
    detailVisible.value = false
    summary.value = { period: null, weeks: [], tasks: [] }
  }
  await load()
}

function exportCurrentPeriod() {
  const semester = currentPeriod.value?.semester || selectedSemester.value
  if (!semester) {
    ElMessage.warning('请先选中一个学期')
    return
  }
  downloadFile(`/api/semester-periods/export?semester=${encodeURIComponent(semester)}`, `${semester}_summary.xlsx`)
}

onMounted(load)
</script>

<style scoped>
.period-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.summary-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
}

.summary-item {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 12px;
}

.summary-item span {
  color: #6b7280;
  display: block;
  font-size: 13px;
  margin-bottom: 6px;
}

.summary-item strong {
  color: #111827;
  font-size: 22px;
}

.detail-toolbar {
  margin-top: 4px;
}
</style>
