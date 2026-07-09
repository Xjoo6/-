<template>
  <div class="page">
    <div class="toolbar">
      <div class="toolbar-left">
        <strong>数据看板</strong>
        <span class="muted">实时统计人员、排班、巡检和异常数据</span>
      </div>
      <div class="toolbar-right">
        <el-button @click="downloadStats">导出统计Excel</el-button>
      </div>
    </div>
    <div class="stats">
      <el-card v-for="item in cards" :key="item.label">
        <div class="stat-value">{{ item.value }}</div>
        <div class="muted">{{ item.label }}</div>
      </el-card>
    </div>

    <div class="rank-grid">
      <RankPanel title="个人任务次数" label-key="name" :rows="personRanks" />
      <RankPanel title="人员类别任务次数" label-key="category_name" :rows="categoryRanks" />
      <RankPanel title="小组任务次数" label-key="group_name" :rows="groupRanks" />
      <RankPanel title="地点异常次数" label-key="location_name" :rows="locationRanks" />
      <RankPanel title="模板使用次数" label-key="template_name" :rows="templateRanks" />
    </div>
  </div>
</template>

<script setup>
import { computed, defineComponent, h, onMounted, ref } from 'vue'
import { api } from '../api'
import { downloadFile } from '../utils/download'

const summary = ref({})
const personRanks = ref([])
const categoryRanks = ref([])
const groupRanks = ref([])
const locationRanks = ref([])
const templateRanks = ref([])
const cards = computed(() => [
  { label: '总人员数', value: summary.value.person_count ?? 0 },
  { label: '人员类别', value: summary.value.category_count ?? 0 },
  { label: '小组数量', value: summary.value.group_count ?? 0 },
  { label: '检查地点', value: summary.value.location_count ?? 0 },
  { label: '已上传课表', value: summary.value.schedule_uploaded_count ?? 0 },
  { label: '未上传课表', value: summary.value.schedule_missing_count ?? 0 },
  { label: '待审批请假', value: summary.value.pending_class_leave_count ?? 0 },
  { label: '模板数量', value: summary.value.template_count ?? 0 },
  { label: '本周任务', value: summary.value.week_task_count ?? 0 },
  { label: '本周值班', value: summary.value.week_duty_count ?? 0 },
  { label: '巡检完成率', value: `${summary.value.inspection_completion_rate ?? 0}%` },
  { label: '异常数量', value: summary.value.abnormal_count ?? 0 }
])

onMounted(async () => {
  await load()
})

async function load() {
  const [summaryData, personData, categoryData, groupData, locationData, templateData] = await Promise.all([
    api.dashboard(),
    api.dashboardPersonTaskCount(),
    api.dashboardCategoryTaskCount(),
    api.dashboardGroupTaskCount(),
    api.dashboardLocationAbnormalCount(),
    api.dashboardTemplateUseCount()
  ])
  summary.value = summaryData
  personRanks.value = sortTop(personData)
  categoryRanks.value = sortTop(categoryData)
  groupRanks.value = sortTop(groupData)
  locationRanks.value = sortTop(locationData)
  templateRanks.value = sortTop(templateData)
}

function sortTop(rows) {
  return [...(rows || [])].sort((a, b) => (b.count || 0) - (a.count || 0)).slice(0, 8)
}

function downloadStats() {
  downloadFile('/api/dashboard/export', 'dashboard_stats.xlsx')
}

const RankPanel = defineComponent({
  props: {
    title: { type: String, required: true },
    labelKey: { type: String, required: true },
    rows: { type: Array, default: () => [] }
  },
  setup(props) {
    return () => {
      const max = Math.max(...props.rows.map((item) => item.count || 0), 1)
      return h('div', { class: 'panel rank-panel' }, [
        h('h3', props.title),
        props.rows.length
          ? props.rows.map((item) =>
              h('div', { class: 'rank-row', key: item[props.labelKey] }, [
                h('div', { class: 'rank-info' }, [
                  h('span', { class: 'rank-name' }, item[props.labelKey] || '未命名'),
                  h('span', { class: 'rank-count' }, String(item.count || 0))
                ]),
                h('div', { class: 'rank-bar' }, [
                  h('div', { class: 'rank-fill', style: { width: `${((item.count || 0) / max) * 100}%` } })
                ])
              ])
            )
          : h('el-empty', { description: '暂无数据' })
      ])
    }
  }
})
</script>

<style scoped>
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 14px;
}

.stat-value {
  font-size: 30px;
  font-weight: 700;
  margin-bottom: 6px;
}

.rank-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 14px;
  margin-top: 16px;
}

.rank-panel h3 {
  margin: 0 0 12px;
  font-size: 16px;
}

.rank-row {
  margin-bottom: 12px;
}

.rank-info {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 6px;
}

.rank-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rank-count {
  font-weight: 700;
}

.rank-bar {
  height: 8px;
  border-radius: 8px;
  background: #edf2f7;
  overflow: hidden;
}

.rank-fill {
  height: 100%;
  border-radius: 8px;
  background: #3b82f6;
}
</style>
