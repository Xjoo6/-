<template>
  <div class="schedule-card">
    <div class="week-switcher">
      <el-button circle :disabled="!canPrev" @click="changeWeek(-1)">‹</el-button>
      <div class="week-title">
        <h2>{{ selectedWeek ? `第 ${selectedWeek.week_no} 周` : '未设置周次' }}</h2>
        <p>{{ selectedWeekRange }}</p>
      </div>
      <el-button circle :disabled="!canNext" @click="changeWeek(1)">›</el-button>
    </div>

    <div class="schedule-scroll">
      <div class="week-days">
        <div class="month-ribbon">{{ monthLabel }}</div>
        <div v-for="day in weekDays" :key="day.weekday" class="day-head">
          <strong>{{ day.name }}</strong>
          <span>{{ day.dateLabel }}</span>
        </div>
      </div>

      <div class="schedule-body">
        <div
          v-for="section in sections"
          :key="section.no"
          class="time-cell"
          :style="{ gridRow: section.no, gridColumn: 1 }"
        >
          <strong>{{ section.no }}</strong>
          <span>{{ section.start }}</span>
          <span>{{ section.end }}</span>
        </div>

        <button
          v-for="cell in gridCells"
          :key="`${cell.weekday}-${cell.section}`"
          class="empty-cell"
          :style="{ gridColumn: cell.weekday + 1, gridRow: cell.section }"
          type="button"
          @click="$emit('cell-click', cell)"
        />

        <button
          v-for="course in weekCourses"
          :key="course.id || `${course.weekday}-${course.start_section}-${course.course_name}`"
          class="course-block"
          :class="[`tone-${courseTone(course)}`, `leave-${course.leave_status || 'normal'}`]"
          :style="courseStyle(course)"
          type="button"
          @click="$emit('course-click', course)"
        >
          <span v-if="leaveStatusLabel(course.leave_status)" class="leave-badge">{{ leaveStatusLabel(course.leave_status) }}</span>
          <span class="course-classroom">{{ course.classroom }}</span>
          <span class="course-name">{{ course.course_name }}</span>
          <span v-if="course.teacher" class="course-teacher">{{ course.teacher }}</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  weeks: { type: Array, default: () => [] },
  modelValue: { type: [Number, String, null], default: null }
})

const emit = defineEmits(['update:modelValue', 'course-click', 'cell-click'])

const sections = [
  { no: 1, start: '08:30', end: '09:15' },
  { no: 2, start: '09:20', end: '10:05' },
  { no: 3, start: '10:25', end: '11:10' },
  { no: 4, start: '11:15', end: '12:00' },
  { no: 5, start: '12:10', end: '12:55' },
  { no: 6, start: '13:00', end: '13:45' },
  { no: 7, start: '14:00', end: '14:45' },
  { no: 8, start: '14:50', end: '15:35' },
  { no: 9, start: '15:45', end: '16:30' },
  { no: 10, start: '16:35', end: '17:20' },
  { no: 11, start: '17:30', end: '18:15' },
  { no: 12, start: '18:30', end: '19:15' },
  { no: 13, start: '19:20', end: '20:05' }
]

const weekdayNames = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

const orderedWeeks = computed(() => {
  const weekMap = new Map()
  props.weeks.forEach((week) => {
    weekMap.set(`${week.semester || ''}-${week.week_no}`, week)
  })
  props.rows.forEach((row) => {
    const key = `${row.semester || ''}-${row.week_no}`
    if (!row.week_no || weekMap.has(key)) return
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
  return [...weekMap.values()].sort((a, b) => {
    const aDate = a.start_date || ''
    const bDate = b.start_date || ''
    if (aDate !== bDate) return aDate.localeCompare(bDate)
    if ((a.semester || '') !== (b.semester || '')) return String(a.semester || '').localeCompare(String(b.semester || ''))
    return Number(a.week_no || 0) - Number(b.week_no || 0)
  })
})

const selectedWeek = computed(() => {
  if (!orderedWeeks.value.length) return null
  return orderedWeeks.value.find((item) => item.id === props.modelValue) ||
    orderedWeeks.value.find((item) => isDateInWeek(new Date(), item)) ||
    orderedWeeks.value.find((item) => item.is_current) ||
    orderedWeeks.value[0]
})

const selectedWeekIndex = computed(() => orderedWeeks.value.findIndex((item) => item.id === selectedWeek.value?.id))
const canPrev = computed(() => selectedWeekIndex.value > 0)
const canNext = computed(() => selectedWeekIndex.value >= 0 && selectedWeekIndex.value < orderedWeeks.value.length - 1)

const selectedWeekRange = computed(() => {
  if (!selectedWeek.value) return '请先在周次管理中维护周次'
  if (!selectedWeek.value.start_date || !selectedWeek.value.end_date) return selectedWeek.value.semester || ''
  return `${selectedWeek.value.start_date} 至 ${selectedWeek.value.end_date}`
})

const monthLabel = computed(() => {
  const date = parseDate(selectedWeek.value?.start_date)
  return date ? `${date.getMonth() + 1}月` : ''
})

const weekDays = computed(() => {
  const start = parseDate(selectedWeek.value?.start_date)
  return weekdayNames.map((name, index) => {
    const date = start ? addDays(start, index) : null
    return {
      weekday: index + 1,
      name,
      dateLabel: date ? `${pad(date.getMonth() + 1)}/${pad(date.getDate())}` : ''
    }
  })
})

const weekCourses = computed(() => {
  if (!selectedWeek.value) return []
  return props.rows
    .filter((item) =>
      Number(item.week_no) === Number(selectedWeek.value.week_no) &&
      String(item.semester || '') === String(selectedWeek.value.semester || '')
    )
    .sort((a, b) =>
      Number(a.weekday || 99) - Number(b.weekday || 99) ||
      Number(a.start_section || 99) - Number(b.start_section || 99)
    )
})

const gridCells = computed(() => {
  const cells = []
  for (let weekday = 1; weekday <= 7; weekday += 1) {
    for (let section = 1; section <= 13; section += 1) {
      cells.push({ weekday, section })
    }
  }
  return cells
})

function changeWeek(delta) {
  const next = orderedWeeks.value[selectedWeekIndex.value + delta]
  if (next) emit('update:modelValue', next.id)
}

function courseStyle(course) {
  const start = Math.max(1, Number(course.start_section || 1))
  const end = Math.max(start, Number(course.end_section || start))
  return {
    gridColumn: Number(course.weekday || 1) + 1,
    gridRow: `${start} / span ${end - start + 1}`
  }
}

function courseTone(course) {
  const seed = String(course.course_name || course.classroom || course.id || '').split('').reduce((sum, char) => sum + char.charCodeAt(0), 0)
  return (seed % 6) + 1
}

function leaveStatusLabel(status) {
  return {
    pending: '请假待审',
    approved: '已请假',
    rejected: '请假驳回'
  }[status] || ''
}

function parseDate(value) {
  if (!value) return null
  const date = new Date(`${value}T00:00:00`)
  return Number.isNaN(date.getTime()) ? null : date
}

function addDays(date, days) {
  const next = new Date(date)
  next.setDate(next.getDate() + days)
  return next
}

function isDateInWeek(date, week) {
  const start = parseDate(week?.start_date)
  const end = parseDate(week?.end_date)
  if (!start || !end) return false
  return date >= start && date <= end
}

function pad(value) {
  return String(value).padStart(2, '0')
}
</script>

<style scoped>
.schedule-card {
  background: #fff;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  overflow: hidden;
}

.week-switcher {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 18px;
  padding: 18px 12px 14px;
  border-bottom: 1px solid #eef2f7;
}

.week-title {
  min-width: 180px;
  text-align: center;
}

.week-title h2 {
  margin: 0;
  font-size: 24px;
  line-height: 1.2;
}

.week-title p {
  margin: 6px 0 0;
  color: #8a94a6;
  font-size: 13px;
}

.schedule-scroll {
  overflow: auto;
}

.week-days {
  display: grid;
  grid-template-columns: 64px repeat(7, minmax(88px, 1fr));
  min-width: 760px;
  position: sticky;
  top: 0;
  z-index: 3;
  background: #fff;
  border-bottom: 1px solid #edf0f5;
}

.month-ribbon {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 58px;
  color: #fff;
  background: #4da3ff;
  font-weight: 700;
  font-size: 18px;
}

.day-head {
  min-height: 58px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border-left: 1px solid #eef2f7;
}

.day-head strong {
  font-size: 18px;
  line-height: 1.1;
}

.day-head span {
  margin-top: 4px;
  color: #9aa3b2;
}

.schedule-body {
  display: grid;
  grid-template-columns: 64px repeat(7, minmax(88px, 1fr));
  grid-template-rows: repeat(13, 74px);
  min-width: 760px;
  background: #f7f8fc;
  position: relative;
}

.time-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #9aa3b2;
  background: #fff;
  border-right: 1px solid #eef2f7;
  border-bottom: 1px solid #f0f2f6;
  line-height: 1.25;
}

.time-cell strong {
  margin-bottom: 4px;
  color: #4b5563;
  font-size: 18px;
}

.time-cell span {
  font-size: 12px;
}

.empty-cell {
  padding: 0;
  border-top: 0;
  border-right: 0;
  border-left: 1px solid rgba(226, 232, 240, 0.45);
  border-bottom: 1px solid rgba(226, 232, 240, 0.38);
  background: transparent;
  cursor: pointer;
}

.empty-cell:hover {
  background: rgba(59, 130, 246, 0.08);
}

.course-block {
  z-index: 2;
  margin: 4px;
  padding: 8px 6px;
  border: 0;
  border-radius: 8px;
  color: #fff;
  text-align: left;
  overflow: hidden;
  cursor: pointer;
  box-shadow: 0 4px 10px rgba(15, 23, 42, 0.12);
}

.course-block span {
  display: block;
}

.leave-badge {
  display: inline-block !important;
  width: fit-content;
  margin-bottom: 5px;
  padding: 2px 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.22);
  font-size: 12px;
  font-weight: 700;
  line-height: 1.2;
}

.course-classroom,
.course-name {
  font-weight: 700;
  font-size: 14px;
  line-height: 1.25;
  word-break: break-all;
}

.course-teacher {
  margin-top: 3px;
  font-size: 13px;
  line-height: 1.2;
  opacity: 0.95;
}

.tone-1 {
  background: linear-gradient(180deg, #2f69c5, #3158ae);
}

.tone-2 {
  background: linear-gradient(180deg, #ff8a4c, #fb6a3c);
}

.tone-3 {
  background: linear-gradient(180deg, #ffb13b, #f59e24);
}

.tone-4 {
  background: linear-gradient(180deg, #16b37a, #0f9f5e);
}

.tone-5 {
  background: linear-gradient(180deg, #4d79f6, #4169e1);
}

.tone-6 {
  background: linear-gradient(180deg, #20b6d6, #169ec3);
}

.leave-pending {
  outline: 2px solid #f59e0b;
  outline-offset: -2px;
}

.leave-approved {
  background: linear-gradient(180deg, #8a94a6, #6b7280);
  opacity: 0.82;
}

.leave-rejected {
  outline: 2px solid #ef4444;
  outline-offset: -2px;
}

@media (max-width: 760px) {
  .schedule-card {
    border-radius: 0;
    border-left: 0;
    border-right: 0;
  }

  .week-switcher {
    padding: 14px 10px 12px;
  }

  .week-title h2 {
    font-size: 22px;
  }

  .week-days,
  .schedule-body {
    grid-template-columns: 58px repeat(7, 84px);
    min-width: 646px;
  }

  .schedule-body {
    grid-template-rows: repeat(13, 72px);
  }

  .day-head strong {
    font-size: 16px;
  }

  .course-classroom,
  .course-name {
    font-size: 13px;
  }
}
</style>
