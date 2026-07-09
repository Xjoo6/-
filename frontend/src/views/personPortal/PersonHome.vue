<template>
  <div class="page">
    <div class="stats">
      <el-card>
        <div class="stat-value">{{ workCount }}</div>
        <div class="muted">我的工作</div>
      </el-card>
      <el-card>
        <div class="stat-value">{{ dutyCount }}</div>
        <div class="muted">我的值班</div>
      </el-card>
      <el-card>
        <div class="stat-value">{{ classSchedules.length }}</div>
        <div class="muted">我的课表记录</div>
      </el-card>
      <el-card>
        <div class="stat-value">{{ inspections.length }}</div>
        <div class="muted">我的巡检任务</div>
      </el-card>
      <el-card>
        <div class="stat-value">{{ pendingInspections }}</div>
        <div class="muted">待提交巡检</div>
      </el-card>
    </div>

    <div class="panel profile">
      <h3>个人信息</h3>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="姓名">{{ profile.person?.name || profile.real_name }}</el-descriptions-item>
        <el-descriptions-item label="手机号">{{ profile.person?.phone || profile.phone }}</el-descriptions-item>
        <el-descriptions-item label="学院">{{ profile.person?.college }}</el-descriptions-item>
        <el-descriptions-item label="班级">{{ profile.person?.class_name }}</el-descriptions-item>
        <el-descriptions-item label="学号">{{ profile.person?.student_no }}</el-descriptions-item>
        <el-descriptions-item label="角色">{{ profile.role }}</el-descriptions-item>
      </el-descriptions>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '../../api'

const profile = ref({})
const schedules = ref([])
const classSchedules = ref([])
const inspections = ref([])
const workCount = computed(() => schedules.value.filter((item) => item.task_type === 'work').length)
const dutyCount = computed(() => schedules.value.filter((item) => item.task_type === 'duty').length)
const pendingInspections = computed(() => inspections.value.filter((item) => item.status !== 'submitted').length)

onMounted(async () => {
  profile.value = await api.myProfile()
  schedules.value = await api.mySchedules()
  classSchedules.value = await api.myClassSchedules()
  inspections.value = await api.myInspections()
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

.profile {
  margin-top: 16px;
}

.profile h3 {
  margin: 0 0 12px;
}
</style>
