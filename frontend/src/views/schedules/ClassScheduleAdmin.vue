<template>
  <div class="class-schedule-page">
    <div class="page-toolbar">
      <div class="filters">
        <el-input
          v-model="personQuery.keyword"
          clearable
          placeholder="搜索姓名 / 手机号 / 学号"
          class="filter-input"
        />
        <el-select v-model="personQuery.category_id" clearable placeholder="人员类别" class="filter-select">
          <el-option v-for="item in categories" :key="item.id" :label="item.category_name" :value="item.id" />
        </el-select>
        <el-select v-model="personQuery.upload_status" placeholder="本周课表状态" class="filter-select">
          <el-option label="全部人员" value="all" />
          <el-option label="本周已上传" value="uploaded" />
          <el-option label="本周未上传" value="missing" />
        </el-select>
        <el-select v-model="selectedSemester" filterable placeholder="选中学期" class="filter-select">
          <el-option v-for="item in semesterOptions" :key="item" :label="item" :value="item" />
        </el-select>
        <el-button @click="loadBaseData">刷新</el-button>
      </div>
      <div class="actions">
        <ImportExportButtons
          :import-api="api.importClassSchedules"
          export-url="/api/class-schedules/export"
          @imported="handleImported"
        />
        <el-button type="primary" @click="openRecognize">上传图片识别</el-button>
        <el-button @click="showMissing">本周未上传统计</el-button>
      </div>
    </div>

    <section class="panel submit-task-panel">
      <div>
        <h3>课表提交任务</h3>
        <p v-if="activeSubmitTask">
          当前发布：{{ activeSubmitTask.semester }}，
          指定第 {{ activeSubmitTask.allowed_weeks.join('、') }} 周，
          指定 {{ activeSubmitTask.person_ids?.length || 0 }} 人
        </p>
        <p v-else class="muted">暂无已发布任务，普通人员暂时不能上传课表。</p>
      </div>
      <div class="submit-task-actions">
        <el-button type="primary" @click="openSubmitTaskDialog">发布课表提交任务</el-button>
        <el-button v-if="activeSubmitTask" type="warning" plain @click="closeSubmitTask(activeSubmitTask)">关闭当前任务</el-button>
      </div>
    </section>

    <section class="panel leave-request-panel">
      <div class="panel-title">
        <span>请假申请</span>
        <div class="leave-request-actions">
          <el-select v-model="leaveQuery.status" class="filter-select" @change="loadLeaveRequests">
            <el-option label="待审批" value="pending" />
            <el-option label="全部" value="" />
            <el-option label="已同意" value="approved" />
            <el-option label="已驳回" value="rejected" />
          </el-select>
          <el-tag type="warning">待审批 {{ pendingLeaveCount }}</el-tag>
          <el-button @click="loadLeaveRequests">刷新</el-button>
        </div>
      </div>
      <el-table :data="leaveRequests" border stripe>
        <el-table-column prop="person_name" label="申请人" width="110" />
        <el-table-column label="课程" min-width="220">
          <template #default="{ row }">{{ formatLeaveSchedule(row.class_schedule) }}</template>
        </el-table-column>
        <el-table-column prop="reason" label="原因" min-width="180" show-overflow-tooltip />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="leaveStatusType(row.status)">{{ leaveStatusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="申请时间" width="170" />
        <el-table-column prop="review_remark" label="审批备注" min-width="140" show-overflow-tooltip />
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="success" :disabled="row.status !== 'pending'" @click="approveLeave(row)">同意</el-button>
            <el-button link type="danger" :disabled="row.status !== 'pending'" @click="rejectLeave(row)">驳回</el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <div class="schedule-layout">
      <section class="panel person-panel">
        <div class="panel-title">
          <span>人员列表</span>
          <el-tag type="info">{{ filteredPersons.length }} 人</el-tag>
        </div>
        <el-table
          :data="filteredPersons"
          border
          stripe
          highlight-current-row
          height="620"
          @row-click="selectPerson"
        >
          <el-table-column prop="name" label="姓名" min-width="100" />
          <el-table-column prop="category_name" label="类别" min-width="110" />
          <el-table-column label="本周课表" width="110">
            <template #default="{ row }">
              <el-tag :type="uploadedCurrentPersonIds.has(row.id) ? 'success' : 'warning'" size="small">
                {{ uploadedCurrentPersonIds.has(row.id) ? '已上传' : '未上传' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <section class="panel schedule-panel">
        <div class="schedule-head">
          <div>
            <h3>{{ selectedPerson ? selectedPerson.name : '请选择人员' }}</h3>
            <p>
              当前只显示本周课表：
              <strong>{{ currentWeekLabel }}</strong>
            </p>
          </div>
          <div class="schedule-actions">
            <el-button :disabled="!selectedPerson" @click="openOtherWeek">查看其他周</el-button>
            <el-button type="primary" :disabled="!selectedPerson || !selectedAdminWeek" @click="openScheduleForm()">
              新增本周课表
            </el-button>
            <el-button type="danger" plain :disabled="!currentSchedules.length" @click="removeVisibleWeekSchedule">
              删除当前周课表{{ currentSchedules.length ? `(${currentSchedules.length})` : '' }}
            </el-button>
            <el-button
              type="danger"
              plain
              :disabled="!selectedCurrentRows.length"
              @click="batchRemoveCurrent"
            >
              批量删除({{ selectedCurrentRows.length }})
            </el-button>
          </div>
        </div>

        <ClassScheduleGrid
          v-if="selectedPerson"
          v-model="selectedAdminWeekId"
          :rows="selectedPersonSchedules"
          :weeks="displayWeeks"
          class="admin-schedule-grid"
          @course-click="openScheduleForm"
        />

        <el-alert
          v-if="!selectedAdminWeek"
          type="warning"
          show-icon
          :closable="false"
          title="还没有设置当前周，请先到周次管理中设置当前周。"
        />

        <el-empty v-else-if="!selectedPerson" description="请先在左侧选择一个人员" />

        <el-table
          v-else
          :data="currentSchedules"
          border
          stripe
          height="560"
          @selection-change="selectedCurrentRows = $event"
        >
          <el-table-column type="selection" width="48" />
          <el-table-column label="星期" width="90">
            <template #default="{ row }">{{ formatWeekday(row.weekday) }}</template>
          </el-table-column>
          <el-table-column prop="start_section" label="开始节次" width="100" />
          <el-table-column prop="end_section" label="结束节次" width="100" />
          <el-table-column prop="course_name" label="课程名称" min-width="180" />
          <el-table-column prop="classroom" label="上课地点" min-width="140" />
          <el-table-column prop="teacher" label="任课教师" min-width="120" />
          <el-table-column prop="source_type" label="来源" width="100" />
          <el-table-column label="请假" width="110">
            <template #default="{ row }">
              <el-tag v-if="leaveStatusLabel(row.leave_status)" :type="leaveStatusType(row.leave_status)">
                {{ leaveStatusLabel(row.leave_status) }}
              </el-tag>
              <span v-else class="muted">无</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openScheduleForm(row)">编辑</el-button>
              <el-button link type="danger" @click="removeSchedule(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>

    <el-dialog v-model="scheduleDialogVisible" :title="editingScheduleId ? '编辑课表' : '新增课表'" width="640px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="人员">
            <el-select v-model="scheduleForm.person_id" disabled style="width: 100%">
              <el-option v-for="item in persons" :key="item.id" :label="item.name" :value="item.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="学年学期">
            <el-input v-model="scheduleForm.semester" disabled />
          </el-form-item>
          <el-form-item label="周次">
            <el-input-number v-model="scheduleForm.week_no" disabled style="width: 100%" />
          </el-form-item>
          <el-form-item label="星期">
            <el-input-number v-model="scheduleForm.weekday" :min="1" :max="7" style="width: 100%" />
          </el-form-item>
          <el-form-item label="开始节次">
            <el-input-number v-model="scheduleForm.start_section" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="结束节次">
            <el-input-number v-model="scheduleForm.end_section" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="开始时间">
            <el-input v-model="scheduleForm.start_time" placeholder="08:30" />
          </el-form-item>
          <el-form-item label="结束时间">
            <el-input v-model="scheduleForm.end_time" placeholder="09:15" />
          </el-form-item>
          <el-form-item label="课程名称">
            <el-input v-model="scheduleForm.course_name" />
          </el-form-item>
          <el-form-item label="上课地点">
            <el-input v-model="scheduleForm.classroom" />
          </el-form-item>
          <el-form-item label="任课教师">
            <el-input v-model="scheduleForm.teacher" />
          </el-form-item>
          <el-form-item label="来源">
            <el-select v-model="scheduleForm.source_type" style="width: 100%">
              <el-option label="手动" value="manual" />
              <el-option label="Excel" value="excel" />
              <el-option label="图片识别" value="image" />
            </el-select>
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="scheduleDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingSchedule" @click="saveSchedule">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="otherWeekVisible" title="查看其他周课表" width="980px">
      <div class="other-week-toolbar">
        <el-select v-model="otherWeekId" filterable placeholder="选择周次" class="week-select" @change="loadOtherWeekSchedules">
          <el-option
            v-for="item in displayWeeks"
            :key="item.id"
            :label="weekLabel(item)"
            :value="item.id"
          />
        </el-select>
        <el-button type="primary" :disabled="!selectedOtherWeek" @click="openScheduleForm(null, selectedOtherWeek)">
          新增该周课表
        </el-button>
      </div>
      <el-table :data="otherWeekSchedules" border stripe height="520">
        <el-table-column label="星期" width="90">
          <template #default="{ row }">{{ formatWeekday(row.weekday) }}</template>
        </el-table-column>
        <el-table-column prop="start_section" label="开始节次" width="100" />
        <el-table-column prop="end_section" label="结束节次" width="100" />
        <el-table-column prop="course_name" label="课程名称" min-width="180" />
        <el-table-column prop="classroom" label="上课地点" min-width="140" />
        <el-table-column prop="teacher" label="任课教师" min-width="120" />
        <el-table-column prop="source_type" label="来源" width="100" />
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openScheduleForm(row)">编辑</el-button>
            <el-button link type="danger" @click="removeSchedule(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="otherWeekVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="recognizeVisible" title="课表图片识别确认" width="980px">
      <el-steps :active="recognizeStep" finish-status="success" simple class="recognize-steps">
        <el-step title="上传图片" />
        <el-step title="识别结果" />
        <el-step title="确认保存" />
      </el-steps>

      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="人员">
            <el-select v-model="uploadForm.person_id" filterable style="width: 100%">
              <el-option v-for="item in persons" :key="item.id" :label="`${item.name} ${item.phone || ''}`" :value="item.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="学年学期">
            <el-input v-model="uploadForm.semester" placeholder="例如 2025-2026-2" />
          </el-form-item>
          <el-form-item label="周次">
            <el-input-number v-model="uploadForm.week_no" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="课表图片">
            <el-upload
              :show-file-list="true"
              :limit="1"
              accept="image/*"
              :auto-upload="false"
              :on-change="selectImage"
              :on-remove="removeImage"
            >
              <el-button>选择图片</el-button>
            </el-upload>
          </el-form-item>
        </div>
      </el-form>

      <div class="recognize-toolbar">
        <div class="recognize-actions">
          <el-button type="primary" :disabled="!selectedFile || !uploadForm.person_id" @click="uploadImage">上传图片</el-button>
          <el-button type="warning" :disabled="!uploadRecord" @click="recognizeImage">开始识别</el-button>
          <el-button :disabled="!uploadRecord || !recognizedItems.length" @click="downloadRecognizeResult">导出识别结果</el-button>
          <el-button type="success" :disabled="!recognizedItems.length" @click="confirmRecognize">确认写入课表</el-button>
        </div>
        <span class="muted">
          {{ uploadRecord ? `上传记录ID：${uploadRecord.id}` : '需要先在系统管理 / AI配置中填写支持图片识别的模型' }}
        </span>
      </div>

      <el-table v-if="recognizedItems.length" :data="recognizedItems" border stripe class="recognized-table">
        <el-table-column label="星期" width="100">
          <template #default="{ row }">
            <el-input-number v-model="row.weekday" :min="1" :max="7" />
          </template>
        </el-table-column>
        <el-table-column label="开始节次" width="120">
          <template #default="{ row }">
            <el-input-number v-model="row.start_section" :min="1" />
          </template>
        </el-table-column>
        <el-table-column label="结束节次" width="120">
          <template #default="{ row }">
            <el-input-number v-model="row.end_section" :min="1" />
          </template>
        </el-table-column>
        <el-table-column label="课程名称" min-width="180">
          <template #default="{ row }">
            <el-input v-model="row.course_name" />
          </template>
        </el-table-column>
        <el-table-column label="上课地点" min-width="150">
          <template #default="{ row }">
            <el-input v-model="row.classroom" />
          </template>
        </el-table-column>
        <el-table-column label="任课教师" min-width="140">
          <template #default="{ row }">
            <el-input v-model="row.teacher" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90">
          <template #default="{ $index }">
            <el-button link type="danger" @click="recognizedItems.splice($index, 1)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-button v-if="recognizedItems.length" class="add-row-btn" @click="addRecognizedRow">添加一行</el-button>

      <template #footer>
        <el-button @click="recognizeVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="submitTaskVisible" title="发布课表提交任务" width="760px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="任务名称">
            <el-input v-model="submitTaskForm.task_name" placeholder="例如：2025-2026-2课表提交" />
          </el-form-item>
          <el-form-item label="学期">
            <el-input v-model="submitTaskForm.semester" disabled />
          </el-form-item>
          <el-form-item label="指定周次" class="wide-field">
            <el-select v-model="submitTaskForm.week_id" filterable style="width: 100%" @change="syncSubmitTaskWeek">
              <el-option
                v-for="week in displayWeeks"
                :key="week.id"
                :label="weekLabel(week)"
                :value="week.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="指定学员" class="wide-field">
            <div class="person-select-tools">
              <el-button size="small" @click="selectFilteredSubmitPersons">选择当前筛选人员</el-button>
              <el-button size="small" @click="selectAllSubmitPersons">选择全部人员</el-button>
              <el-button size="small" @click="submitTaskForm.person_ids = []">清空</el-button>
            </div>
            <el-select
              v-model="submitTaskForm.person_ids"
              multiple
              filterable
              collapse-tags
              collapse-tags-tooltip
              style="width: 100%"
            >
              <el-option
                v-for="person in persons"
                :key="person.id"
                :label="`${person.name} ${person.category_name || ''} ${person.student_no || ''}`"
                :value="person.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="备注" class="wide-field">
            <el-input v-model="submitTaskForm.remark" type="textarea" :rows="3" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="submitTaskVisible = false">取消</el-button>
        <el-button type="primary" @click="saveSubmitTask">发布</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import ImportExportButtons from '../../components/ImportExportButtons.vue'
import ClassScheduleGrid from '../../components/ClassScheduleGrid.vue'
import { api } from '../../api'
import { downloadFile } from '../../utils/download'

const persons = ref([])
const categories = ref([])
const weeks = ref([])
const allScheduleRows = ref([])
const submitTasks = ref([])
const leaveRequests = ref([])
const currentSchedules = ref([])
const selectedPersonSchedules = ref([])
const otherWeekSchedules = ref([])
const selectedCurrentRows = ref([])
const uploadedCurrentPersonIds = ref(new Set())
const selectedPersonId = ref(null)
const selectedAdminWeekId = ref(null)
const otherWeekVisible = ref(false)
const otherWeekId = ref(null)
const scheduleDialogVisible = ref(false)
const savingSchedule = ref(false)
const editingScheduleId = ref(null)
const recognizeVisible = ref(false)
const recognizeStep = ref(0)
const selectedFile = ref(null)
const uploadRecord = ref(null)
const recognizedItems = ref([])
const submitTaskVisible = ref(false)

const personQuery = reactive({
  keyword: '',
  category_id: null,
  upload_status: 'all'
})

const leaveQuery = reactive({
  status: 'pending'
})

const scheduleForm = reactive({
  person_id: null,
  semester: '',
  week_no: 1,
  weekday: 1,
  start_section: 1,
  end_section: 2,
  start_time: '',
  end_time: '',
  course_name: '',
  classroom: '',
  teacher: '',
  source_type: 'manual'
})

const uploadForm = reactive({
  person_id: null,
  semester: '',
  week_no: 1
})

const submitTaskForm = reactive({
  task_name: '',
  semester: '',
  week_id: null,
  allowed_weeks: [1],
  person_ids: [],
  remark: ''
})

const currentWeek = computed(() => weeks.value.find((item) => item.is_current) || null)
const selectedPerson = computed(() => persons.value.find((item) => item.id === selectedPersonId.value) || null)
const selectedOtherWeek = computed(() => displayWeeks.value.find((item) => item.id === otherWeekId.value) || null)
const activeSubmitTask = computed(() => submitTasks.value.find((item) => item.status === 'published') || null)
const pendingLeaveCount = computed(() => leaveRequests.value.filter((item) => item.status === 'pending').length)
const selectedSemester = ref(localStorage.getItem('selected_semester') || '')
const semesterOptions = computed(() =>
  [...new Set(weeks.value.map((item) => item.semester).filter(Boolean))].sort().reverse()
)

const displayWeeks = computed(() => {
  return weeks.value
    .filter((week) => !selectedSemester.value || week.semester === selectedSemester.value)
    .sort((a, b) => {
    const aDate = a.start_date || ''
    const bDate = b.start_date || ''
    if (aDate !== bDate) return aDate.localeCompare(bDate)
    if ((a.semester || '') !== (b.semester || '')) return String(a.semester || '').localeCompare(String(b.semester || ''))
    return Number(a.week_no || 0) - Number(b.week_no || 0)
  })
})

const selectedAdminWeek = computed(() =>
  displayWeeks.value.find((item) => item.id === selectedAdminWeekId.value) ||
  displayWeeks.value.find((item) => item.is_current) ||
  displayWeeks.value[0] ||
  null
)

const currentWeekLabel = computed(() => {
  if (selectedAdminWeek.value) return weekLabel(selectedAdminWeek.value)
  if (!currentWeek.value) return '未设置当前周'
  return weekLabel(selectedAdminWeek.value)
})

const filteredPersons = computed(() => {
  const keyword = personQuery.keyword.trim().toLowerCase()
  return persons.value.filter((person) => {
    const text = [person.name, person.phone, person.student_no].filter(Boolean).join(' ').toLowerCase()
    const matchKeyword = !keyword || text.includes(keyword)
    const matchCategory = !personQuery.category_id || person.category_id === personQuery.category_id
    const uploaded = uploadedCurrentPersonIds.value.has(person.id)
    const matchUpload =
      personQuery.upload_status === 'all' ||
      (personQuery.upload_status === 'uploaded' && uploaded) ||
      (personQuery.upload_status === 'missing' && !uploaded)
    return matchKeyword && matchCategory && matchUpload
  })
})

function weekLabel(week) {
  if (!week) return ''
  const range = week.start_date && week.end_date ? `（${week.start_date} 至 ${week.end_date}）` : ''
  return `${week.semester} 第${week.week_no}周${range}`
}

function formatWeekday(value) {
  const names = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日']
  return names[Number(value) - 1] || value
}

function leaveStatusLabel(status) {
  return {
    pending: '待审批',
    approved: '已同意',
    rejected: '已驳回'
  }[status] || ''
}

function leaveStatusType(status) {
  return {
    pending: 'warning',
    approved: 'success',
    rejected: 'danger'
  }[status] || 'info'
}

function formatLeaveSchedule(schedule) {
  if (!schedule) return '课表已删除'
  return `${schedule.course_name || '未命名课程'}｜${schedule.semester || ''} 第${schedule.week_no || '-'}周 ${formatWeekday(schedule.weekday)} 第${schedule.start_section || '-'}-${schedule.end_section || '-'}节`
}

async function loadBaseData() {
  const [personData, categoryData, weekData, scheduleData, taskData, leaveData] = await Promise.all([
    api.listPersons({ page_size: 1000 }),
    api.listCategories({ page_size: 500 }),
    api.listSemesterWeeks({ status: 'enabled', page_size: 200 }),
    api.listClassSchedules({ page_size: 10000 }),
    api.listClassScheduleSubmitTasks({ page_size: 100 }),
    api.listClassScheduleLeaveRequests({ status: leaveQuery.status, page_size: 100 })
  ])
  persons.value = personData.items || []
  categories.value = categoryData.items || []
  weeks.value = weekData.items || []
  allScheduleRows.value = scheduleData.items || []
  submitTasks.value = taskData.items || []
  leaveRequests.value = leaveData.items || []
  if (selectedSemester.value && !semesterOptions.value.includes(selectedSemester.value)) {
    selectedSemester.value = ''
  }
  if (!selectedSemester.value && semesterOptions.value.length) {
    const current = weeks.value.find((item) => item.is_current) || findTodayWeek(weeks.value)
    selectedSemester.value = current?.semester || semesterOptions.value[0]
  }
  if (!displayWeeks.value.some((item) => item.id === selectedAdminWeekId.value)) {
    selectedAdminWeekId.value = findTodayWeek(displayWeeks.value)?.id ||
      displayWeeks.value.find((item) => item.is_current)?.id ||
      displayWeeks.value[0]?.id ||
      null
  }
  await loadCurrentWeekPersonIds()
  if (!selectedPersonId.value && filteredPersons.value.length) {
    selectedPersonId.value = filteredPersons.value[0].id
  }
  await loadCurrentSchedules()
}

async function loadLeaveRequests() {
  const data = await api.listClassScheduleLeaveRequests({ status: leaveQuery.status, page_size: 100 })
  leaveRequests.value = data.items || []
}

async function loadCurrentWeekPersonIds() {
  const week = selectedAdminWeek.value
  if (!week) {
    uploadedCurrentPersonIds.value = new Set()
    return
  }
  const data = await api.listClassSchedules({
    semester: week.semester,
    week_no: week.week_no,
    page_size: 5000
  })
  uploadedCurrentPersonIds.value = new Set((data.items || []).map((item) => item.person_id).filter(Boolean))
}

async function selectPerson(row) {
  selectedPersonId.value = row.id
  await loadCurrentSchedules()
}

async function loadCurrentSchedules() {
  selectedCurrentRows.value = []
  selectedPersonSchedules.value = []
  if (!selectedPersonId.value) {
    currentSchedules.value = []
    return
  }
  const data = await api.listClassSchedules({
    person_id: selectedPersonId.value,
    page_size: 5000
  })
  selectedPersonSchedules.value = sortScheduleItems(data.items || [])
  refreshVisibleScheduleList()
}

function refreshVisibleScheduleList() {
  selectedCurrentRows.value = []
  const week = selectedAdminWeek.value
  if (!week) {
    currentSchedules.value = []
    return
  }
  currentSchedules.value = selectedPersonSchedules.value.filter((item) =>
    String(item.semester || '') === String(week.semester || '') &&
    Number(item.week_no) === Number(week.week_no)
  )
}

function openScheduleForm(row = null, targetWeek = null) {
  if (!selectedPerson.value) {
    ElMessage.warning('请先选择人员')
    return
  }
  const week = row
    ? { semester: row.semester, week_no: row.week_no }
    : targetWeek || selectedAdminWeek.value
  if (!week) {
    ElMessage.warning('请先设置当前周')
    return
  }
  editingScheduleId.value = row?.id || null
  Object.assign(scheduleForm, {
    person_id: row?.person_id || selectedPerson.value.id,
    semester: row?.semester || week.semester,
    week_no: row?.week_no || week.week_no,
    weekday: row?.weekday || 1,
    start_section: row?.start_section || 1,
    end_section: row?.end_section || 2,
    start_time: row?.start_time || '',
    end_time: row?.end_time || '',
    course_name: row?.course_name || '',
    classroom: row?.classroom || '',
    teacher: row?.teacher || '',
    source_type: row?.source_type || 'manual'
  })
  scheduleDialogVisible.value = true
}

async function saveSchedule() {
  savingSchedule.value = true
  try {
    const payload = {
      ...scheduleForm,
      week_no: Number(scheduleForm.week_no),
      weekday: Number(scheduleForm.weekday),
      start_section: Number(scheduleForm.start_section),
      end_section: Number(scheduleForm.end_section)
    }
    if (editingScheduleId.value) {
      await api.updateClassSchedule(editingScheduleId.value, payload)
    } else {
      await api.createClassSchedule(payload)
    }
    ElMessage.success('保存成功')
    scheduleDialogVisible.value = false
    await afterScheduleChanged()
  } finally {
    savingSchedule.value = false
  }
}

async function removeSchedule(row) {
  await ElMessageBox.confirm(`确定删除「${row.course_name || '该课程'}」吗？`, '删除确认', { type: 'warning' })
  await api.deleteClassSchedule(row.id)
  ElMessage.success('删除成功')
  await afterScheduleChanged()
}

async function batchRemoveCurrent() {
  await ElMessageBox.confirm(`确定批量删除选中的 ${selectedCurrentRows.value.length} 条本周课表吗？`, '批量删除确认', {
    type: 'warning'
  })
  await api.batchDeleteClassSchedules({ ids: selectedCurrentRows.value.map((item) => item.id) })
  ElMessage.success('批量删除成功')
  await afterScheduleChanged()
}

async function removeVisibleWeekSchedule() {
  if (!selectedPerson.value || !selectedAdminWeek.value || !currentSchedules.value.length) return
  await ElMessageBox.confirm(
    `确定删除「${selectedPerson.value.name}」第 ${selectedAdminWeek.value.week_no} 周的 ${currentSchedules.value.length} 条课表吗？删除后可重新上传。`,
    '删除课表确认',
    { type: 'warning', confirmButtonText: '删除课表', cancelButtonText: '取消' }
  )
  const data = await api.batchDeleteClassSchedules({ ids: currentSchedules.value.map((item) => item.id) })
  ElMessage.success(`已删除 ${data.deleted ?? currentSchedules.value.length} 条课表`)
  await afterScheduleChanged()
}

function openSubmitTaskDialog() {
  const existing = activeSubmitTask.value
  const defaultWeek = existing
    ? displayWeeks.value.find((week) =>
      String(week.semester || '') === String(existing.semester || '') &&
      Number(week.week_no) === Number(existing.allowed_weeks?.[0])
    )
    : selectedAdminWeek.value
  Object.assign(submitTaskForm, {
    task_name: existing?.task_name || `${defaultWeek?.semester || selectedSemester.value || ''}第${defaultWeek?.week_no || ''}周课表提交任务`,
    semester: existing?.semester || defaultWeek?.semester || selectedSemester.value || '',
    week_id: defaultWeek?.id || null,
    allowed_weeks: existing?.allowed_weeks?.length ? [...existing.allowed_weeks] : [defaultWeek?.week_no || 1],
    person_ids: existing?.person_ids?.length ? [...existing.person_ids] : filteredPersons.value.map((item) => item.id),
    remark: existing?.remark || ''
  })
  submitTaskVisible.value = true
}

function syncSubmitTaskWeek() {
  const week = displayWeeks.value.find((item) => item.id === submitTaskForm.week_id)
  if (!week) return
  submitTaskForm.semester = week.semester
  submitTaskForm.allowed_weeks = [Number(week.week_no)]
  if (!submitTaskForm.task_name) {
    submitTaskForm.task_name = `${week.semester}第${week.week_no}周课表提交任务`
  }
}

function selectFilteredSubmitPersons() {
  submitTaskForm.person_ids = filteredPersons.value.map((item) => item.id)
}

function selectAllSubmitPersons() {
  submitTaskForm.person_ids = persons.value.map((item) => item.id)
}

async function saveSubmitTask() {
  if (!submitTaskForm.semester) {
    ElMessage.warning('请填写学期')
    return
  }
  if (!submitTaskForm.week_id) {
    ElMessage.warning('请选择要发布的周次')
    return
  }
  if (!submitTaskForm.allowed_weeks.length) {
    ElMessage.warning('请选择要发布的周次')
    return
  }
  if (!submitTaskForm.person_ids.length) {
    ElMessage.warning('请至少指定一名学员')
    return
  }
  await api.createClassScheduleSubmitTask({
    task_name: submitTaskForm.task_name,
    week_id: submitTaskForm.week_id,
    allowed_weeks: submitTaskForm.allowed_weeks,
    person_ids: submitTaskForm.person_ids,
    remark: submitTaskForm.remark,
    status: 'published'
  })
  ElMessage.success('课表提交任务已发布')
  submitTaskVisible.value = false
  await loadBaseData()
}

async function closeSubmitTask(task) {
  await ElMessageBox.confirm(`确定关闭「${task.task_name}」吗？关闭后普通人员不能继续上传。`, '关闭确认', {
    type: 'warning'
  })
  await api.closeClassScheduleSubmitTask(task.id)
  ElMessage.success('已关闭')
  await loadBaseData()
}

async function afterScheduleChanged() {
  const scheduleData = await api.listClassSchedules({ page_size: 10000 })
  allScheduleRows.value = scheduleData.items || []
  if (!selectedAdminWeekId.value) {
    selectedAdminWeekId.value = displayWeeks.value.find((item) => item.is_current)?.id || displayWeeks.value[0]?.id || null
  }
  await loadCurrentWeekPersonIds()
  await loadCurrentSchedules()
  await loadLeaveRequests()
  if (otherWeekVisible.value) await loadOtherWeekSchedules()
}

async function approveLeave(row) {
  const { value } = await ElMessageBox.prompt('审批备注（可选）', '同意请假', {
    confirmButtonText: '同意',
    cancelButtonText: '取消',
    inputType: 'textarea'
  })
  await api.approveClassScheduleLeaveRequest(row.id, { review_remark: value || '' })
  ElMessage.success('已同意请假')
  await afterScheduleChanged()
}

async function rejectLeave(row) {
  const { value } = await ElMessageBox.prompt('请输入驳回原因（可选）', '驳回请假', {
    confirmButtonText: '驳回',
    cancelButtonText: '取消',
    inputType: 'textarea'
  })
  await api.rejectClassScheduleLeaveRequest(row.id, { review_remark: value || '' })
  ElMessage.success('已驳回请假')
  await afterScheduleChanged()
}

async function openOtherWeek() {
  if (!selectedPerson.value) {
    ElMessage.warning('请先选择人员')
    return
  }
  otherWeekId.value = selectedAdminWeek.value?.id || displayWeeks.value[0]?.id || null
  otherWeekVisible.value = true
  await loadOtherWeekSchedules()
}

async function loadOtherWeekSchedules() {
  if (!selectedPersonId.value || !selectedOtherWeek.value) {
    otherWeekSchedules.value = []
    return
  }
  const data = await api.listClassSchedules({
    person_id: selectedPersonId.value,
    semester: selectedOtherWeek.value.semester,
    week_no: selectedOtherWeek.value.week_no,
    page_size: 500
  })
  otherWeekSchedules.value = sortScheduleItems(data.items || [])
}

async function handleImported() {
  await afterScheduleChanged()
}

async function showMissing() {
  await loadCurrentWeekPersonIds()
  const targetIds = activeSubmitTask.value?.person_ids || []
  const targetPeople = targetIds.length
    ? persons.value.filter((item) => targetIds.includes(item.id))
    : persons.value
  const missing = targetPeople.filter((item) => !uploadedCurrentPersonIds.value.has(item.id))
  const content = missing.length
    ? missing.map((item) => `${item.name}${item.class_name ? `（${item.class_name}）` : ''}`).join('<br>')
    : '本周所有人员都已有课表'
  ElMessageBox.alert(content, '本周未上传课表人员', { dangerouslyUseHTMLString: true })
}

function openRecognize() {
  const defaultPerson = selectedPerson.value || filteredPersons.value[0] || persons.value[0]
  uploadForm.person_id = defaultPerson?.id || null
  uploadForm.semester = selectedAdminWeek.value?.semester || ''
  uploadForm.week_no = selectedAdminWeek.value?.week_no || 1
  selectedFile.value = null
  uploadRecord.value = null
  recognizedItems.value = []
  recognizeStep.value = 0
  recognizeVisible.value = true
}

function selectImage(file) {
  selectedFile.value = file.raw
}

function removeImage() {
  selectedFile.value = null
}

async function uploadImage() {
  const formData = new FormData()
  formData.append('person_id', uploadForm.person_id)
  formData.append('file', selectedFile.value)
  uploadRecord.value = await api.uploadClassScheduleImage(formData)
  recognizeStep.value = 1
  ElMessage.success('上传成功')
}

async function recognizeImage() {
  const data = await api.recognizeClassSchedule({
    record_id: uploadRecord.value.id,
    semester: uploadForm.semester,
    week_no: uploadForm.week_no
  })
  recognizedItems.value = sortScheduleItems(data.items || [])
  recognizeStep.value = 2
  ElMessage.success('识别完成，请确认结果')
}

function addRecognizedRow() {
  recognizedItems.value.push({
    semester: uploadForm.semester,
    week_no: uploadForm.week_no,
    weekday: 1,
    start_section: 1,
    end_section: 2,
    course_name: '',
    classroom: '',
    teacher: ''
  })
  recognizedItems.value = sortScheduleItems(recognizedItems.value)
}

async function confirmRecognize() {
  const items = sortScheduleItems(recognizedItems.value.map((item) => ({
    ...item,
    semester: item.semester || uploadForm.semester,
    week_no: item.week_no || uploadForm.week_no
  })))
  await api.confirmClassSchedule({ record_id: uploadRecord.value.id, items })
  ElMessage.success('课表已写入')
  recognizeVisible.value = false
  if (uploadForm.person_id) selectedPersonId.value = uploadForm.person_id
  await afterScheduleChanged()
}

function downloadRecognizeResult() {
  downloadFile(`/api/class-schedules/upload-records/${uploadRecord.value.id}/export`, `class_schedule_ai_record_${uploadRecord.value.id}.xlsx`)
}

function sortScheduleItems(items) {
  return [...items].sort((a, b) =>
    Number(a.weekday || 99) - Number(b.weekday || 99) ||
    Number(a.start_section || 99) - Number(b.start_section || 99) ||
    Number(a.end_section || 99) - Number(b.end_section || 99)
  )
}

function findTodayWeek(items) {
  const today = new Date()
  return items.find((week) => {
    const start = parseDateValue(week.start_date)
    const end = parseDateValue(week.end_date)
    return start && end && today >= start && today <= end
  })
}

function parseDateValue(value) {
  if (!value) return null
  const date = new Date(`${value}T00:00:00`)
  return Number.isNaN(date.getTime()) ? null : date
}

watch(selectedAdminWeekId, async () => {
  await loadCurrentWeekPersonIds()
  refreshVisibleScheduleList()
})

watch(selectedSemester, async (semester) => {
  if (semester) localStorage.setItem('selected_semester', semester)
  else localStorage.removeItem('selected_semester')
  const week = findTodayWeek(displayWeeks.value) ||
    displayWeeks.value.find((item) => item.is_current) ||
    displayWeeks.value[0] ||
    null
  selectedAdminWeekId.value = week?.id || null
  otherWeekId.value = selectedAdminWeekId.value
  await loadCurrentWeekPersonIds()
  refreshVisibleScheduleList()
})

onMounted(loadBaseData)
</script>

<style scoped>
.class-schedule-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.page-toolbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
}

.filters,
.actions,
.schedule-actions,
.recognize-actions,
.other-week-toolbar {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.filter-input {
  width: 240px;
}

.filter-select {
  width: 160px;
}

.schedule-layout {
  display: grid;
  grid-template-columns: 370px minmax(0, 1fr);
  gap: 16px;
}

.submit-task-panel {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
}

.submit-task-panel h3 {
  margin: 0 0 6px;
}

.submit-task-panel p {
  margin: 0;
  color: #6b7280;
}

.submit-task-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.leave-request-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.panel {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 16px;
}

.panel-title,
.schedule-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  margin-bottom: 14px;
}

.schedule-head h3 {
  margin: 0 0 6px;
  font-size: 18px;
}

.schedule-head p {
  margin: 0;
  color: #6b7280;
}

.admin-schedule-grid {
  margin-bottom: 14px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 16px;
}

.wide-field {
  grid-column: 1 / -1;
}

.person-select-tools {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.recognize-steps {
  margin-bottom: 16px;
}

.recognize-toolbar {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.muted {
  color: #6b7280;
}

.recognized-table {
  margin-top: 12px;
}

.add-row-btn {
  margin-top: 12px;
}

.week-select {
  min-width: 320px;
}

@media (max-width: 980px) {
  .schedule-layout {
    grid-template-columns: 1fr;
  }

  .filter-input,
  .filter-select,
  .week-select {
    width: 100%;
  }

  .form-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .page-toolbar,
  .submit-task-panel,
  .filters,
  .actions,
  .schedule-head,
  .schedule-actions,
  .recognize-toolbar,
  .recognize-actions,
  .other-week-toolbar,
  .leave-request-actions {
    align-items: stretch;
    flex-direction: column;
    width: 100%;
  }

  .filters > *,
  .submit-task-actions > *,
  .actions > *,
  .schedule-actions > *,
  .recognize-actions > *,
  .other-week-toolbar > *,
  .leave-request-actions > * {
    width: 100% !important;
  }

  .person-panel,
  .schedule-panel {
    padding: 12px;
  }
}
</style>
