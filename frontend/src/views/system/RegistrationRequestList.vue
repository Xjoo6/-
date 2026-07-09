<template>
  <div class="page">
    <div class="toolbar">
      <div class="toolbar-left">
        <el-input v-model="query.keyword" clearable placeholder="搜索学号/姓名/手机号/学院/班级" style="width: 280px" @keyup.enter="load" />
        <el-select v-model="query.status" clearable placeholder="状态" style="width: 130px" @change="load">
          <el-option label="待审核" value="pending" />
          <el-option label="已同意" value="approved" />
          <el-option label="已拒绝" value="rejected" />
        </el-select>
        <el-button @click="load">搜索</el-button>
      </div>
    </div>

    <div class="panel">
      <el-table :data="rows" border stripe>
        <el-table-column prop="student_no" label="学号" min-width="120" />
        <el-table-column prop="name" label="姓名" min-width="100" />
        <el-table-column prop="phone" label="手机号" min-width="120" />
        <el-table-column prop="college" label="学院" min-width="140" />
        <el-table-column prop="class_name" label="班级" min-width="120" />
        <el-table-column label="其他信息" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ formatExtraFields(row.extra_fields) }}</template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusMap[row.status]?.type || 'info'">{{ statusMap[row.status]?.label || row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="reviewer_name" label="审核人" min-width="100" />
        <el-table-column prop="review_remark" label="审核备注" min-width="160" show-overflow-tooltip />
        <el-table-column prop="created_at" label="申请时间" min-width="170" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'pending'">
              <el-button link type="primary" @click="approve(row)">同意</el-button>
              <el-button link type="danger" @click="reject(row)">拒绝</el-button>
            </template>
            <el-button v-if="row.person_id" link type="primary" @click="goPersonList">修改信息</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="query.page"
        v-model:page-size="query.page_size"
        layout="total, prev, pager, next"
        :total="total"
        style="margin-top: 14px"
        @current-change="load"
      />
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api'

const router = useRouter()
const rows = ref([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20, keyword: '', status: 'pending' })
const statusMap = {
  pending: { label: '待审核', type: 'warning' },
  approved: { label: '已同意', type: 'success' },
  rejected: { label: '已拒绝', type: 'danger' }
}

async function load() {
  const data = await api.listRegistrationRequests(query)
  rows.value = data.items || []
  total.value = data.total || 0
}

async function approve(row) {
  await ElMessageBox.confirm(`同意 ${row.name || row.student_no} 的注册申请？同意后会自动创建人员信息和普通人员账号。`, '同意申请', {
    type: 'warning',
    confirmButtonText: '同意',
    cancelButtonText: '取消'
  })
  await api.approveRegistrationRequest(row.id, {})
  ElMessage.success('已同意，账号已开通')
  load()
}

async function reject(row) {
  const { value } = await ElMessageBox.prompt('可填写拒绝原因，留空也可以。', '拒绝申请', {
    confirmButtonText: '拒绝',
    cancelButtonText: '取消',
    inputType: 'textarea'
  })
  await api.rejectRegistrationRequest(row.id, { review_remark: value })
  ElMessage.success('已拒绝申请')
  load()
}

function goPersonList() {
  router.push('/persons')
}

function formatExtraFields(extraFields) {
  if (!extraFields || !Object.keys(extraFields).length) return '-'
  return Object.entries(extraFields)
    .filter(([, value]) => value)
    .map(([key, value]) => `${key}：${value}`)
    .join('；') || '-'
}

onMounted(load)
</script>
