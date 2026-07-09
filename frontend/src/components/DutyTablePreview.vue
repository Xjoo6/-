<template>
  <div class="duty-preview">
    <div class="table-wrap">
      <table class="duty-table">
        <thead>
          <tr v-if="data.title">
            <th class="title-cell" :colspan="tableColumnCount">{{ data.title }}</th>
          </tr>
          <tr>
            <th class="group-head">{{ data.corner_header || '' }}</th>
            <th class="slot-head">{{ data.row_header || '时间段' }}</th>
            <th v-for="weekday in data.weekdays" :key="weekday.value">{{ weekday.label }}</th>
            <th v-if="showContactColumn" class="contact-head">{{ data.side_header || '联系人名单' }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(slot, index) in data.time_slots" :key="slot.key">
            <td
              v-if="isGroupStart(index)"
              class="group-cell"
              :rowspan="groupRowspan(index)"
            >
              {{ slot.group }}
            </td>
            <td class="slot">{{ slot.label }}</td>
            <td
              v-for="weekday in data.weekdays"
              :key="weekday.value"
              class="editable-cell"
              @click="emitCell(slot.key, weekday.value)"
            >
              <div class="cell-text">{{ cellText(slot.key, weekday.value) }}</div>
            </td>
            <td v-if="showContactColumn && index === 0" class="contact-cell" :rowspan="data.time_slots.length || 1">
              <div v-for="contact in data.contacts" :key="contact.id || `${contact.name}-${contact.phone}`">
                {{ contact.name }}{{ contact.phone }}
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="contacts" v-if="!showContactColumn && data.contacts?.length">
      <h3>{{ data.side_header || '联系人名单' }}</h3>
      <el-table :data="data.contacts" border size="small">
        <el-table-column prop="name" label="姓名" />
        <el-table-column prop="phone" label="手机号" />
        <el-table-column prop="college" label="学院" />
        <el-table-column prop="class_name" label="班级" />
        <el-table-column prop="student_no" label="学号" />
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  data: {
    type: Object,
    required: true
  }
})
const emit = defineEmits(['cell-click'])

const showContactColumn = computed(() => props.data.show_contacts !== false && props.data.contacts?.length)
const tableColumnCount = computed(() => 2 + (props.data.weekdays?.length || 0) + (showContactColumn.value ? 1 : 0))

function cellText(slotKey, weekday) {
  return props.data.matrix?.[String(slotKey)]?.[String(weekday)] || ''
}

function emitCell(slotKey, weekday) {
  const records = props.data.cells?.[String(slotKey)]?.[String(weekday)] || []
  emit('cell-click', { slotKey, weekday, records })
}

function isGroupStart(index) {
  const slots = props.data.time_slots || []
  if (index === 0) return true
  return (slots[index]?.group || '') !== (slots[index - 1]?.group || '')
}

function groupRowspan(index) {
  const slots = props.data.time_slots || []
  const group = slots[index]?.group || ''
  let count = 0
  for (let cursor = index; cursor < slots.length; cursor += 1) {
    if ((slots[cursor]?.group || '') !== group) break
    count += 1
  }
  return count || 1
}
</script>

<style scoped>
.duty-preview {
  margin-top: 14px;
}

.table-wrap {
  overflow-x: auto;
}

.duty-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  background: #fff;
}

.duty-table th,
.duty-table td {
  border: 1px solid #111827;
  padding: 8px;
  text-align: center;
  vertical-align: middle;
  min-width: 96px;
}

.duty-table th {
  background: #fff;
  font-weight: 700;
}

.title-cell {
  font-size: 20px;
  line-height: 1.3;
}

.group-head,
.group-cell {
  width: 76px;
}

.slot-head,
.slot {
  width: 110px;
}

.slot,
.group-cell {
  font-weight: 500;
}

.cell-text {
  min-height: 42px;
  white-space: pre-line;
  line-height: 1.6;
}

.editable-cell {
  cursor: pointer;
}

.editable-cell:hover {
  background: #f0f7ff;
}

.contact-head,
.contact-cell {
  width: 190px;
}

.contact-cell {
  text-align: left;
  line-height: 1.45;
  white-space: pre-line;
}

.contacts {
  margin-top: 18px;
}

.contacts h3 {
  margin: 0 0 10px;
}
</style>
