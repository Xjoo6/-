<template>
  <div class="page">
    <el-tabs v-model="activeTab">
      <el-tab-pane label="管理员账号" name="users">
        <div class="toolbar">
          <div class="toolbar-left">
            <el-input v-model="query.keyword" clearable placeholder="搜索账号/姓名/手机号" style="width: 240px" @keyup.enter="load" />
            <el-select v-model="query.status" clearable placeholder="状态" style="width: 130px">
              <el-option label="启用" value="enabled" />
              <el-option label="停用" value="disabled" />
            </el-select>
            <el-button @click="load">搜索</el-button>
          </div>
          <div class="toolbar-right">
            <el-button type="primary" @click="openCreate">新增管理员</el-button>
          </div>
        </div>

        <div class="panel">
          <el-table :data="rows" border stripe>
            <el-table-column prop="username" label="账号" />
            <el-table-column prop="real_name" label="姓名" />
            <el-table-column prop="phone" label="手机号" />
            <el-table-column prop="status" label="状态" width="100" />
            <el-table-column prop="created_at" label="创建时间" min-width="160" />
            <el-table-column label="操作" width="260" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
                <el-button link type="warning" @click="resetPassword(row)">重置密码</el-button>
                <el-popconfirm title="确认删除这个管理员账号？" confirm-button-text="删除" cancel-button-text="取消" @confirm="remove(row)">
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
      </el-tab-pane>

      <el-tab-pane label="注册账号控制" name="registration">
        <div class="toolbar">
          <div class="toolbar-left">
            <span class="muted">控制普通人员申请账号时需要填写的信息。</span>
          </div>
          <div class="toolbar-right">
            <el-button @click="loadRegistrationFields">刷新</el-button>
            <el-button type="primary" @click="openFieldCreate">新增字段</el-button>
          </div>
        </div>

        <div class="panel">
          <el-table :data="registrationFields" border stripe>
            <el-table-column prop="sort_order" label="排序" width="80" />
            <el-table-column prop="field_label" label="字段名称" min-width="120" />
            <el-table-column prop="field_key" label="字段标识" min-width="140" />
            <el-table-column prop="field_type" label="类型" width="100">
              <template #default="{ row }">{{ row.field_type === 'select' ? '下拉选择' : '文本输入' }}</template>
            </el-table-column>
            <el-table-column label="显示" width="90">
              <template #default="{ row }">
                <el-tag :type="row.enabled ? 'success' : 'info'">{{ row.enabled ? '显示' : '隐藏' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="是否必填" width="100">
              <template #default="{ row }">
                <el-tag :type="row.required ? 'danger' : 'info'">{{ row.required ? '必填' : '选填' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="字段来源" width="100">
              <template #default="{ row }">
                <el-tag :type="row.builtin ? 'warning' : 'primary'">{{ row.builtin ? '内置' : '自定义' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="模板选项" min-width="180">
              <template #default="{ row }">
                <span>{{ row.options?.length ? row.options.join('、') : '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openFieldEdit(row)">编辑</el-button>
                <el-popconfirm
                  v-if="!row.builtin"
                  title="确认删除这个注册字段？"
                  confirm-button-text="删除"
                  cancel-button-text="取消"
                  @confirm="deleteField(row)"
                >
                  <template #reference>
                    <el-button link type="danger">删除</el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="visible" :title="editing?.id ? '编辑管理员' : '新增管理员'" width="560px">
      <el-form label-position="top">
        <el-form-item label="账号">
          <el-input v-model="form.username" :disabled="Boolean(editing?.id)" placeholder="用于登录，不能重复" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="form.real_name" />
        </el-form-item>
        <el-form-item label="手机号">
          <el-input v-model="form.phone" />
        </el-form-item>
        <el-form-item :label="editing?.id ? '新密码（不填则不修改）' : '密码'">
          <el-input v-model="form.password" show-password placeholder="默认 123456，至少6位" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status" style="width: 100%">
            <el-option label="启用" value="enabled" />
            <el-option label="停用" value="disabled" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="fieldVisible" :title="fieldEditing?.id ? '编辑注册字段' : '新增注册字段'" width="620px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="字段名称">
            <el-input v-model="fieldForm.field_label" placeholder="例如：学院" />
          </el-form-item>
          <el-form-item label="字段标识">
            <el-input v-model="fieldForm.field_key" :disabled="Boolean(fieldEditing?.builtin)" placeholder="例如：college_name" />
          </el-form-item>
          <el-form-item label="字段类型">
            <el-select v-model="fieldForm.field_type" style="width: 100%">
              <el-option label="文本输入" value="text" />
              <el-option label="下拉选择" value="select" />
            </el-select>
          </el-form-item>
          <el-form-item label="排序">
            <el-input-number v-model="fieldForm.sort_order" :min="0" style="width: 100%" />
          </el-form-item>
          <el-form-item label="是否显示">
            <el-switch v-model="fieldForm.enabled" active-text="显示" inactive-text="隐藏" />
          </el-form-item>
          <el-form-item label="是否必填">
            <el-switch v-model="fieldForm.required" active-text="必填" inactive-text="选填" />
          </el-form-item>
        </div>
        <el-form-item label="模板选项">
          <el-input
            v-model="fieldForm.optionsText"
            type="textarea"
            :rows="5"
            placeholder="下拉选择时使用；每行一个选项。例如：信息工程学院"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="fieldVisible = false">取消</el-button>
        <el-button type="primary" @click="saveField">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api'

const activeTab = ref('users')
const rows = ref([])
const total = ref(0)
const visible = ref(false)
const editing = ref(null)
const query = reactive({ page: 1, page_size: 20, keyword: '', status: '' })
const form = reactive({
  username: '',
  real_name: '',
  phone: '',
  password: '123456',
  status: 'enabled'
})

const registrationFields = ref([])
const fieldVisible = ref(false)
const fieldEditing = ref(null)
const fieldForm = reactive({
  field_key: '',
  field_label: '',
  field_type: 'text',
  required: false,
  enabled: true,
  sort_order: 100,
  optionsText: ''
})

function resetForm(row = null) {
  editing.value = row
  form.username = row?.username || ''
  form.real_name = row?.real_name || ''
  form.phone = row?.phone || ''
  form.password = row ? '' : '123456'
  form.status = row?.status || 'enabled'
}

async function load() {
  const data = await api.listAdminUsers(query)
  rows.value = data.items || []
  total.value = data.total || 0
}

function openCreate() {
  resetForm()
  visible.value = true
}

function openEdit(row) {
  resetForm(row)
  visible.value = true
}

async function save() {
  if (!form.username && !editing.value?.id) {
    ElMessage.warning('请输入管理员账号')
    return
  }
  if (form.password && form.password.length < 6) {
    ElMessage.warning('密码至少6位')
    return
  }
  if (editing.value?.id) {
    await api.updateAdminUser(editing.value.id, {
      real_name: form.real_name,
      phone: form.phone,
      password: form.password,
      status: form.status
    })
    ElMessage.success('更新成功')
  } else {
    const data = await api.createAdminUser({ ...form })
    await ElMessageBox.alert(`账号：${data.user.username}\n默认密码：${data.default_password}`, '管理员账号已创建')
  }
  visible.value = false
  load()
}

async function resetPassword(row) {
  const data = await api.resetPassword(row.id, { new_password: '123456' })
  await ElMessageBox.alert(`账号：${row.username}\n新密码：${data.default_password}`, '密码已重置')
}

async function remove(row) {
  await api.deleteAdminUser(row.id)
  ElMessage.success('删除成功')
  load()
}

async function loadRegistrationFields() {
  registrationFields.value = await api.listRegistrationFields()
}

function resetFieldForm(row = null) {
  fieldEditing.value = row
  fieldForm.field_key = row?.field_key || ''
  fieldForm.field_label = row?.field_label || ''
  fieldForm.field_type = row?.field_type || 'text'
  fieldForm.required = Boolean(row?.required)
  fieldForm.enabled = row?.enabled ?? true
  fieldForm.sort_order = row?.sort_order ?? 100
  fieldForm.optionsText = (row?.options || []).join('\n')
}

function openFieldCreate() {
  resetFieldForm()
  fieldVisible.value = true
}

function openFieldEdit(row) {
  resetFieldForm(row)
  fieldVisible.value = true
}

async function saveField() {
  if (!fieldForm.field_label.trim()) {
    ElMessage.warning('请输入字段名称')
    return
  }
  const payload = {
    field_key: fieldForm.field_key,
    field_label: fieldForm.field_label,
    field_type: fieldForm.field_type,
    required: fieldForm.required,
    enabled: fieldForm.enabled,
    sort_order: fieldForm.sort_order,
    options: fieldForm.optionsText
  }
  if (fieldEditing.value?.id) {
    await api.updateRegistrationField(fieldEditing.value.id, payload)
    ElMessage.success('更新成功')
  } else {
    await api.createRegistrationField(payload)
    ElMessage.success('创建成功')
  }
  fieldVisible.value = false
  loadRegistrationFields()
}

async function deleteField(row) {
  await api.deleteRegistrationField(row.id)
  ElMessage.success('删除成功')
  loadRegistrationFields()
}

watch(activeTab, (tab) => {
  if (tab === 'registration') loadRegistrationFields()
})

onMounted(() => {
  load()
  loadRegistrationFields()
})
</script>

<style scoped>
.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 12px;
}

@media (max-width: 700px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
