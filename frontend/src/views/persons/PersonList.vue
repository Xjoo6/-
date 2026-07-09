<template>
  <CrudTable
    ref="tableRef"
    :columns="columns"
    :fields="fields"
    :list="api.listPersons"
    :create="api.createPerson"
    :update="api.updatePerson"
    :remove-api="api.deletePerson"
    :batch-remove-api="api.batchDeletePersons"
  >
    <template #toolbar>
      <ImportExportButtons :import-api="api.importPersons" export-url="/api/persons/export" @imported="tableRef?.load()" />
    </template>
    <template #row-actions="{ row }">
      <el-button link type="primary" @click="createAccount(row)">开通账号</el-button>
      <el-button link type="warning" @click="resetAccount(row)">重置密码</el-button>
    </template>
  </CrudTable>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import CrudTable from '../../components/CrudTable.vue'
import ImportExportButtons from '../../components/ImportExportButtons.vue'
import { api } from '../../api'

const categories = ref([])
const tableRef = ref(null)
const taskTypes = ['巡检', '值班', '考试保障', '考场布置', '搬运物资', '安检', '视频监考', '设备检查', '送餐 / 物资配送', '听安排']

const columns = [
  { prop: 'name', label: '姓名' },
  { prop: 'phone', label: '手机号' },
  { prop: 'college', label: '学院' },
  { prop: 'class_name', label: '班级' },
  { prop: 'student_no', label: '学号' },
  { prop: 'category_name', label: '人员类别' },
  { prop: 'max_task_count', label: '最大次数' },
  { prop: 'status', label: '状态' }
]

const fields = computed(() => [
  { prop: 'name', label: '姓名' },
  { prop: 'phone', label: '手机号' },
  { prop: 'college', label: '学院' },
  { prop: 'class_name', label: '班级' },
  { prop: 'student_no', label: '学号' },
  { prop: 'category_id', label: '人员类别', type: 'select', options: categories.value.map((item) => ({ label: item.category_name, value: item.id })) },
  { prop: 'task_types', label: '可参与任务类型', type: 'multiple', options: taskTypes.map((item) => ({ label: item, value: item })) },
  { prop: 'max_task_count', label: '最大任务次数', type: 'number', default: 3 },
  { prop: 'status', label: '状态', type: 'select', default: 'enabled', options: [{ label: '启用', value: 'enabled' }, { label: '停用', value: 'disabled' }] },
  { prop: 'remark', label: '备注', type: 'textarea' }
])

function unwrapUserPayload(data) {
  if (!data) return {}
  if (data.user) return data
  return { user: data, default_password: null, created: false }
}

onMounted(async () => {
  const data = await api.listCategories({ page_size: 200 })
  categories.value = data.items || []
})

async function createAccount(row) {
  const data = unwrapUserPayload(await api.createPersonUser(row.id, {}))
  const user = data.user
  if (!user) {
    ElMessage.error('账号开通失败：接口没有返回用户信息')
    return
  }
  await ElMessageBox.alert(
    `账号：${user.username}\n${data.default_password ? `默认密码：${data.default_password}` : '该人员已开通过账号，可直接使用原密码登录。'}`,
    data.created ? '普通人员账号已开通' : '普通人员账号已存在'
  )
}

async function resetAccount(row) {
  if (!row.student_no && !row.phone) {
    await ElMessageBox.alert('该人员没有学号或手机号，无法确定默认账号。', '提示')
    return
  }
  const created = unwrapUserPayload(await api.createPersonUser(row.id, {}))
  const user = created.user
  if (!user?.id) {
    ElMessage.error('重置失败：没有找到该人员对应账号')
    return
  }
  const data = await api.resetPassword(user.id, { new_password: '123456' })
  await ElMessageBox.alert(`账号：${user.username}\n新密码：${data.default_password}`, '密码已重置')
}
</script>
