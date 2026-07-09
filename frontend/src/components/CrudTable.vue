<template>
  <div class="page">
    <div class="toolbar">
      <div class="toolbar-left">
        <el-input v-model="query.keyword" clearable placeholder="搜索关键词" style="width: 220px" @keyup.enter="load" />
        <el-button @click="load">搜索</el-button>
      </div>
      <div class="toolbar-right">
        <slot name="toolbar" />
        <el-button
          v-if="batchRemoveApi"
          type="danger"
          plain
          :disabled="!selectedRows.length"
          @click="batchRemove"
        >
          批量删除{{ selectedRows.length ? `(${selectedRows.length})` : '' }}
        </el-button>
        <el-button type="primary" @click="openCreate">新增</el-button>
      </div>
    </div>

    <div class="panel">
      <el-table :data="rows" border stripe row-key="id" @selection-change="handleSelectionChange">
        <el-table-column v-if="batchRemoveApi" type="selection" width="48" />
        <el-table-column
          v-for="column in columns"
          :key="column.prop"
          :prop="column.prop"
          :label="column.label"
          :min-width="column.width || 120"
        />
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <slot name="row-actions" :row="row" />
            <el-popconfirm title="确认删除这条数据？" confirm-button-text="删除" cancel-button-text="取消" @confirm="remove(row)">
              <template #reference>
                <el-button link type="danger">删除</el-button>
              </template>
            </el-popconfirm>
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

    <el-dialog v-model="visible" :title="editing?.id ? '编辑' : '新增'" width="620px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item v-for="field in fields" :key="field.prop" :label="field.label">
            <el-select v-if="field.type === 'select'" v-model="form[field.prop]" clearable filterable style="width: 100%">
              <el-option v-for="option in field.options || []" :key="option.value" :label="option.label" :value="option.value" />
            </el-select>
            <el-select v-else-if="field.type === 'multiple'" v-model="form[field.prop]" multiple clearable filterable style="width: 100%">
              <el-option v-for="option in field.options || []" :key="option.value" :label="option.label" :value="option.value" />
            </el-select>
            <el-input-number v-else-if="field.type === 'number'" v-model="form[field.prop]" :min="0" style="width: 100%" />
            <el-input v-else v-model="form[field.prop]" :type="field.type === 'textarea' ? 'textarea' : 'text'" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

const props = defineProps({
  columns: { type: Array, required: true },
  fields: { type: Array, required: true },
  list: { type: Function, required: true },
  create: { type: Function, required: true },
  update: { type: Function, required: true },
  removeApi: { type: Function, required: true },
  batchRemoveApi: Function
})

const rows = ref([])
const total = ref(0)
const visible = ref(false)
const editing = ref(null)
const form = reactive({})
const query = reactive({ page: 1, page_size: 20, keyword: '' })
const selectedRows = ref([])

function resetForm(row = {}) {
  Object.keys(form).forEach((key) => delete form[key])
  props.fields.forEach((field) => {
    form[field.prop] = row[field.prop] ?? field.default ?? (field.type === 'multiple' ? [] : '')
  })
}

async function load() {
  const data = await props.list(query)
  rows.value = data.items || data || []
  total.value = data.total || rows.value.length
  selectedRows.value = []
}

function openCreate() {
  editing.value = null
  resetForm()
  visible.value = true
}

function openEdit(row) {
  editing.value = row
  resetForm(row)
  visible.value = true
}

async function save() {
  if (editing.value?.id) await props.update(editing.value.id, form)
  else await props.create(form)
  ElMessage.success('保存成功')
  visible.value = false
  load()
}

async function remove(row) {
  await props.removeApi(row.id)
  ElMessage.success('删除成功')
  load()
}

function handleSelectionChange(selection) {
  selectedRows.value = selection
}

async function batchRemove() {
  const ids = selectedRows.value.map((item) => item.id).filter(Boolean)
  if (!ids.length) return
  await ElMessageBox.confirm(`确认删除选中的 ${ids.length} 条数据？删除后不可恢复。`, '批量删除确认', {
    type: 'warning',
    confirmButtonText: '批量删除',
    cancelButtonText: '取消'
  })
  const data = await props.batchRemoveApi({ ids })
  ElMessage.success(`批量删除成功：${data.deleted ?? ids.length} 条`)
  load()
}

defineExpose({ load })
onMounted(load)
</script>
