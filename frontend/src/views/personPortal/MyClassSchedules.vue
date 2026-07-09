<template>
  <div class="my-class-schedules">
    <div class="task-banner" :class="{ warning: !activeTask }">
      <span v-if="activeTask">
        当前任务：{{ activeTask.semester }}，允许上传第 {{ activeTask.allowed_weeks.join('、') }} 周课表
      </span>
      <span v-else>管理员还没有发布课表提交任务，暂时不能上传课表。</span>
    </div>

    <div class="schedule-tools">
      <span class="tool-hint">点击课程可编辑、删除或请假；点击空白节次可新增课程。</span>
      <el-button type="primary" @click="openScheduleForm()">新增课程</el-button>
      <el-button type="danger" plain :disabled="!currentWeekRows.length" @click="deleteCurrentWeek">
        删除当前周课表{{ currentWeekRows.length ? `(${currentWeekRows.length})` : '' }}
      </el-button>
    </div>

    <ClassScheduleGrid
      v-model="selectedWeekId"
      :rows="rows"
      :weeks="displayWeeks"
      @course-click="openCourseActions"
      @cell-click="openScheduleForm(null, $event)"
    />

    <el-button class="upload-fab" type="primary" circle size="large" :disabled="!canUploadSelectedWeek" @click="openUpload">+</el-button>

    <el-dialog v-model="visible" title="上传课表图片识别" width="900px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="学年学期">
            <el-input v-model="form.semester" disabled />
          </el-form-item>
          <el-form-item label="周次">
            <el-select v-model="form.week_no" style="width: 100%">
              <el-option v-for="weekNo in allowedUploadWeeks" :key="weekNo" :label="`第 ${weekNo} 周`" :value="weekNo" />
            </el-select>
          </el-form-item>
          <el-form-item label="课表图片">
            <el-upload :auto-upload="false" :limit="1" accept="image/*" :on-change="selectImage" :on-remove="removeImage">
              <el-button>选择图片</el-button>
            </el-upload>
          </el-form-item>
        </div>
      </el-form>
      <div class="dialog-toolbar">
        <el-button type="primary" :disabled="!selectedFile" @click="uploadImage">上传</el-button>
        <el-button type="warning" :disabled="!record" @click="recognize">识别</el-button>
        <el-button type="success" :disabled="!items.length" @click="confirm">确认保存</el-button>
      </div>
      <el-table v-if="items.length" :data="items" border stripe>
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
        <el-table-column label="课程名称">
          <template #default="{ row }">
            <el-input v-model="row.course_name" />
          </template>
        </el-table-column>
        <el-table-column label="上课地点">
          <template #default="{ row }">
            <el-input v-model="row.classroom" />
          </template>
        </el-table-column>
        <el-table-column label="教师">
          <template #default="{ row }">
            <el-input v-model="row.teacher" />
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <el-dialog v-model="courseActionVisible" title="课表操作" width="520px">
      <div v-if="selectedCourse" class="course-summary">
        <h3>{{ selectedCourse.course_name || '未命名课程' }}</h3>
        <p>{{ formatWeekday(selectedCourse.weekday) }} 第 {{ selectedCourse.start_section }}-{{ selectedCourse.end_section }} 节</p>
        <p>{{ selectedCourse.classroom || '未填写地点' }} {{ selectedCourse.teacher || '' }}</p>
        <el-tag v-if="leaveStatusLabel(selectedCourse.leave_status)" :type="leaveStatusType(selectedCourse.leave_status)">
          {{ leaveStatusLabel(selectedCourse.leave_status) }}
        </el-tag>
      </div>
      <template #footer>
        <el-button @click="courseActionVisible = false">关闭</el-button>
        <el-button type="primary" @click="editSelectedCourse">编辑</el-button>
        <el-button type="danger" plain @click="deleteSelectedCourse">删除</el-button>
        <el-button type="warning" :disabled="!canRequestLeave(selectedCourse)" @click="openLeaveDialog">请假</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="scheduleDialogVisible" :title="editingScheduleId ? '编辑课表' : '新增课表'" width="640px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="学年学期">
            <el-input v-model="scheduleForm.semester" />
          </el-form-item>
          <el-form-item label="周次">
            <el-input-number v-model="scheduleForm.week_no" :min="1" style="width: 100%" />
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
        </div>
      </el-form>
      <template #footer>
        <el-button @click="scheduleDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingSchedule" @click="saveSchedule">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="leaveDialogVisible" title="申请请假" width="520px">
      <el-form label-position="top">
        <el-form-item label="请假原因">
          <el-input v-model="leaveForm.reason" type="textarea" :rows="4" maxlength="300" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="leaveDialogVisible = false">取消</el-button>
        <el-button type="warning" @click="submitLeaveRequest">提交申请</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api'
import { useUserStore } from '../../store/user'
import ClassScheduleGrid from '../../components/ClassScheduleGrid.vue'

const userStore = useUserStore()
const rows = ref([])
const weeks = ref([])
const activeTask = ref(null)
const selectedWeekId = ref(null)
const visible = ref(false)
const courseActionVisible = ref(false)
const scheduleDialogVisible = ref(false)
const leaveDialogVisible = ref(false)
const savingSchedule = ref(false)
const editingScheduleId = ref(null)
const selectedCourse = ref(null)
const selectedFile = ref(null)
const record = ref(null)
const items = ref([])
const form = reactive({ semester: '', week_no: 1 })
const leaveForm = reactive({ reason: '' })
const scheduleForm = reactive({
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

const displayWeeks = computed(() => {
  if (activeTask.value?.week_items?.length) {
    return activeTask.value.week_items
      .filter((week) => String(week.semester || '') === String(activeTask.value.semester || ''))
      .sort(sortWeeks)
  }
  const weekMap = new Map()
  weeks.value.forEach((week) => {
    weekMap.set(`${week.semester || ''}-${week.week_no}`, week)
  })
  rows.value.forEach((row) => {
    if (!row.week_no) return
    const key = `${row.semester || ''}-${row.week_no}`
    if (weekMap.has(key)) return
    weekMap.set(key, {
      id: `row-${key}`,
      semester: row.semester || '',
      week_no: row.week_no,
      start_date: '',
      end_date: '',
      is_current: false,
      status: 'enabled'
    })
  })
  return [...weekMap.values()].sort(sortWeeks)
})

const selectedWeek = computed(() =>
  displayWeeks.value.find((item) => item.id === selectedWeekId.value) ||
  displayWeeks.value.find((item) => allowedUploadWeeks.value.includes(Number(item.week_no))) ||
  displayWeeks.value[0] ||
  null
)

const currentWeekRows = computed(() => {
  if (!selectedWeek.value) return []
  return rows.value.filter((item) =>
    String(item.semester || '') === String(selectedWeek.value.semester || '') &&
    Number(item.week_no) === Number(selectedWeek.value.week_no)
  )
})

const allowedUploadWeeks = computed(() => activeTask.value?.allowed_weeks || [])
const canUploadSelectedWeek = computed(() => {
  if (!activeTask.value || !selectedWeek.value) return false
  return String(selectedWeek.value.semester || '') === String(activeTask.value.semester || '') &&
    allowedUploadWeeks.value.includes(Number(selectedWeek.value.week_no))
})

async function load() {
  const [scheduleRows, taskData] = await Promise.all([
    api.myClassSchedules(),
    api.myClassScheduleSubmitTask()
  ])
  rows.value = sortScheduleItems(scheduleRows || [])
  weeks.value = []
  activeTask.value = taskData || null
  const publishedWeek = displayWeeks.value.find((item) => allowedUploadWeeks.value.includes(Number(item.week_no)))
  if (publishedWeek && selectedWeekId.value !== publishedWeek.id) {
    selectedWeekId.value = publishedWeek.id
  } else if (!selectedWeekId.value || !displayWeeks.value.some((item) => item.id === selectedWeekId.value)) {
    selectedWeekId.value =
      publishedWeek?.id ||
      findTodayWeek(displayWeeks.value)?.id ||
      displayWeeks.value.find((item) => item.is_current)?.id ||
      displayWeeks.value[0]?.id ||
      null
  }
}

watch(selectedWeek, (week) => {
  if (!week) return
  form.semester = activeTask.value?.semester || week.semester || ''
  form.week_no = allowedUploadWeeks.value.includes(Number(week.week_no)) ? week.week_no : (allowedUploadWeeks.value[0] || 1)
})

function openUpload() {
  if (!canUploadSelectedWeek.value) {
    ElMessage.warning('当前周次不允许上传，请切换到管理员指定的周次')
    return
  }
  if (selectedWeek.value) {
    form.semester = activeTask.value.semester || selectedWeek.value.semester || ''
    form.week_no = selectedWeek.value.week_no || allowedUploadWeeks.value[0] || 1
  }
  visible.value = true
  selectedFile.value = null
  record.value = null
  items.value = []
}

function selectImage(file) {
  selectedFile.value = file.raw
}

function removeImage() {
  selectedFile.value = null
}

async function uploadImage() {
  const formData = new FormData()
  formData.append('person_id', userStore.user.person_id)
  formData.append('file', selectedFile.value)
  record.value = await api.uploadClassScheduleImage(formData)
  ElMessage.success('上传成功')
}

async function recognize() {
  const data = await api.recognizeClassSchedule({ record_id: record.value.id, semester: form.semester, week_no: form.week_no })
  items.value = sortScheduleItems(data.items || [])
  ElMessage.success('识别完成，请确认')
}

async function confirm() {
  const normalizedItems = sortScheduleItems(items.value.map((item) => ({
    ...item,
    semester: item.semester || form.semester,
    week_no: item.week_no || form.week_no
  })))
  await api.confirmClassSchedule({ record_id: record.value.id, items: normalizedItems })
  ElMessage.success('保存成功')
  visible.value = false
  await load()
}

function openCourseActions(course) {
  selectedCourse.value = course
  courseActionVisible.value = true
}

function openScheduleForm(row = null, targetSlot = null) {
  const week = row ? { semester: row.semester, week_no: row.week_no } : selectedWeek.value
  editingScheduleId.value = row?.id || null
  Object.assign(scheduleForm, {
    semester: row?.semester || week?.semester || activeTask.value?.semester || '',
    week_no: row?.week_no || week?.week_no || allowedUploadWeeks.value[0] || 1,
    weekday: row?.weekday || targetSlot?.weekday || 1,
    start_section: row?.start_section || targetSlot?.section || 1,
    end_section: row?.end_section || targetSlot?.section || 2,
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
  if (!scheduleForm.semester) {
    ElMessage.warning('请填写学期')
    return
  }
  savingSchedule.value = true
  try {
    const payload = {
      ...scheduleForm,
      week_no: Number(scheduleForm.week_no),
      weekday: Number(scheduleForm.weekday),
      start_section: Number(scheduleForm.start_section),
      end_section: Number(scheduleForm.end_section),
      source_type: 'manual'
    }
    if (editingScheduleId.value) {
      await api.updateMyClassSchedule(editingScheduleId.value, payload)
    } else {
      await api.createMyClassSchedule(payload)
    }
    ElMessage.success('课表已保存')
    scheduleDialogVisible.value = false
    courseActionVisible.value = false
    await load()
  } finally {
    savingSchedule.value = false
  }
}

function editSelectedCourse() {
  if (!selectedCourse.value) return
  courseActionVisible.value = false
  openScheduleForm(selectedCourse.value)
}

async function deleteSelectedCourse() {
  if (!selectedCourse.value) return
  await ElMessageBox.confirm(`确定删除「${selectedCourse.value.course_name || '该课程'}」吗？`, '删除确认', { type: 'warning' })
  await api.deleteMyClassSchedule(selectedCourse.value.id)
  ElMessage.success('删除成功')
  courseActionVisible.value = false
  await load()
}

function openLeaveDialog() {
  if (!canRequestLeave(selectedCourse.value)) return
  leaveForm.reason = ''
  leaveDialogVisible.value = true
}

async function submitLeaveRequest() {
  if (!selectedCourse.value) return
  if (!leaveForm.reason.trim()) {
    ElMessage.warning('请填写请假原因')
    return
  }
  await api.requestMyClassScheduleLeave(selectedCourse.value.id, { reason: leaveForm.reason.trim() })
  ElMessage.success('请假申请已提交，请等待管理员审批')
  leaveDialogVisible.value = false
  courseActionVisible.value = false
  await load()
}

async function deleteCurrentWeek() {
  if (!selectedWeek.value || !currentWeekRows.value.length) return
  await ElMessageBox.confirm(
    `确定删除第 ${selectedWeek.value.week_no} 周的 ${currentWeekRows.value.length} 条课表吗？删除后可重新上传。`,
    '删除课表确认',
    { type: 'warning', confirmButtonText: '删除课表', cancelButtonText: '取消' }
  )
  const data = await api.deleteMyClassSchedules({ ids: currentWeekRows.value.map((item) => item.id) })
  ElMessage.success(`已删除 ${data.deleted ?? currentWeekRows.value.length} 条课表`)
  await load()
}

function sortScheduleItems(items) {
  return [...items].sort((a, b) =>
    Number(a.weekday || 99) - Number(b.weekday || 99) ||
    Number(a.start_section || 99) - Number(b.start_section || 99) ||
    Number(a.end_section || 99) - Number(b.end_section || 99)
  )
}

function sortWeeks(a, b) {
  const aDate = a.start_date || ''
  const bDate = b.start_date || ''
  if (aDate !== bDate) return aDate.localeCompare(bDate)
  if ((a.semester || '') !== (b.semester || '')) return String(a.semester || '').localeCompare(String(b.semester || ''))
  return Number(a.week_no || 0) - Number(b.week_no || 0)
}

function canRequestLeave(course) {
  if (!course) return false
  return !['pending', 'approved'].includes(course.leave_status)
}

function leaveStatusLabel(status) {
  return {
    pending: '请假待审批',
    approved: '请假成功',
    rejected: '请假已驳回'
  }[status] || ''
}

function leaveStatusType(status) {
  return {
    pending: 'warning',
    approved: 'success',
    rejected: 'danger'
  }[status] || 'info'
}

function formatWeekday(value) {
  const names = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日']
  return names[Number(value) - 1] || value
}

function findTodayWeek(items) {
  const today = new Date()
  return items.find((week) => {
    const start = parseDate(week.start_date)
    const end = parseDate(week.end_date)
    return start && end && today >= start && today <= end
  })
}

function parseDate(value) {
  if (!value) return null
  const date = new Date(`${value}T00:00:00`)
  return Number.isNaN(date.getTime()) ? null : date
}

onMounted(load)
</script>

<style scoped>
.my-class-schedules {
  position: relative;
  min-height: calc(100vh - 96px);
}

.dialog-toolbar {
  display: flex;
  gap: 10px;
  margin: 12px 0;
  flex-wrap: wrap;
}

.task-banner {
  padding: 12px 14px;
  margin-bottom: 12px;
  border: 1px solid #b7eb8f;
  border-radius: 8px;
  color: #135200;
  background: #f6ffed;
}

.task-banner.warning {
  border-color: #ffd591;
  color: #ad4e00;
  background: #fff7e6;
}

.schedule-tools {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  align-items: center;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.tool-hint {
  margin-right: auto;
  color: #6b7280;
  font-size: 13px;
}

.course-summary h3 {
  margin: 0 0 8px;
}

.course-summary p {
  margin: 4px 0;
  color: #606266;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 16px;
}

.upload-fab {
  position: fixed;
  right: 32px;
  bottom: 32px;
  z-index: 20;
  width: 56px;
  height: 56px;
  font-size: 30px;
  box-shadow: 0 10px 26px rgba(37, 99, 235, 0.32);
}

@media (max-width: 760px) {
  .my-class-schedules {
    margin: 0 -10px;
  }

  .dialog-toolbar {
    flex-direction: column;
  }

  .dialog-toolbar > *,
  .schedule-tools > * {
    width: 100%;
  }

  .tool-hint {
    margin-right: 0;
  }

  .form-grid {
    grid-template-columns: 1fr;
  }

  .upload-fab {
    right: 20px;
    bottom: 22px;
  }
}
</style>
