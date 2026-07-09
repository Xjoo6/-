<template>
  <CrudTable
    :columns="columns"
    :fields="fields"
    :list="api.listCategories"
    :create="api.createCategory"
    :update="api.updateCategory"
    :remove-api="api.deleteCategory"
    :batch-remove-api="api.batchDeleteCategories"
  />
</template>

<script setup>
import CrudTable from '../../components/CrudTable.vue'
import { api } from '../../api'

const columns = [
  { prop: 'category_name', label: '类别名称' },
  { prop: 'description', label: '类别说明' },
  { prop: 'status', label: '状态' },
  { prop: 'created_at', label: '创建时间', width: 180 }
]

const fields = [
  { prop: 'category_name', label: '类别名称' },
  { prop: 'description', label: '类别说明', type: 'textarea' },
  { prop: 'status', label: '状态', type: 'select', default: 'enabled', options: [{ label: '启用', value: 'enabled' }, { label: '停用', value: 'disabled' }] }
]
</script>
