<template>
  <CrudTable
    :columns="columns"
    :fields="fields"
    :list="api.listGroups"
    :create="api.createGroup"
    :update="api.updateGroup"
    :remove-api="api.deleteGroup"
    :batch-remove-api="api.batchDeleteGroups"
  >
    <template #row-actions="{ row }">
      <el-button link type="primary" @click="openMembers(row)">成员</el-button>
    </template>
  </CrudTable>

  <el-dialog v-model="memberVisible" :title="`${currentGroup?.group_name || ''} 成员管理`" width="680px">
    <div class="toolbar">
      <div class="toolbar-left">
        <el-select v-model="selectedPersonId" filterable placeholder="选择人员" style="width: 260px">
          <el-option v-for="item in persons" :key="item.id" :label="`${item.name} ${item.phone || ''}`" :value="item.id" />
        </el-select>
        <el-button type="primary" @click="addMember">添加成员</el-button>
      </div>
    </div>
    <el-table :data="members" border stripe>
      <el-table-column prop="person_name" label="姓名" />
      <el-table-column prop="phone" label="手机号" />
      <el-table-column prop="role" label="角色" />
      <el-table-column label="操作" width="120">
        <template #default="{ row }">
          <el-button link type="danger" @click="removeMember(row)">移除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-dialog>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import CrudTable from '../../components/CrudTable.vue'
import { api } from '../../api'

const categories = ref([])
const persons = ref([])
const members = ref([])
const memberVisible = ref(false)
const currentGroup = ref(null)
const selectedPersonId = ref(null)

const columns = [
  { prop: 'group_name', label: '小组名称' },
  { prop: 'category_name', label: '所属类别' },
  { prop: 'leader_name', label: '组长' },
  { prop: 'member_count', label: '成员数' },
  { prop: 'status', label: '状态' },
  { prop: 'remark', label: '备注' }
]

const fields = computed(() => [
  { prop: 'group_name', label: '小组名称' },
  { prop: 'category_id', label: '所属人员类别', type: 'select', options: categories.value.map((item) => ({ label: item.category_name, value: item.id })) },
  { prop: 'leader_id', label: '组长', type: 'select', options: persons.value.map((item) => ({ label: item.name, value: item.id })) },
  { prop: 'status', label: '状态', type: 'select', default: 'enabled', options: [{ label: '启用', value: 'enabled' }, { label: '停用', value: 'disabled' }] },
  { prop: 'remark', label: '备注', type: 'textarea' }
])

onMounted(async () => {
  categories.value = (await api.listCategories({ page_size: 200 })).items || []
  persons.value = (await api.listPersons({ page_size: 500 })).items || []
})

async function openMembers(row) {
  currentGroup.value = row
  selectedPersonId.value = null
  members.value = await api.listGroupMembers(row.id)
  memberVisible.value = true
}

async function addMember() {
  if (!selectedPersonId.value) return
  await api.addGroupMember(currentGroup.value.id, { person_id: selectedPersonId.value })
  ElMessage.success('添加成功')
  members.value = await api.listGroupMembers(currentGroup.value.id)
}

async function removeMember(row) {
  await api.removeGroupMember(currentGroup.value.id, row.person_id)
  ElMessage.success('移除成功')
  members.value = await api.listGroupMembers(currentGroup.value.id)
}
</script>
