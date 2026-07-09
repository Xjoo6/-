<template>
  <div class="login-page">
    <el-card class="login-card">
      <h2>校园工作自动排班与巡检管理系统</h2>
      <p class="muted">管理员和普通人员统一登录</p>

      <el-tabs v-model="activeTab" stretch>
        <el-tab-pane label="登录" name="login">
          <el-form :model="form" label-position="top" @keyup.enter="submit">
            <el-form-item label="账号">
              <el-input v-model="form.username" placeholder="请输入账号" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="form.password" type="password" show-password placeholder="请输入密码" />
            </el-form-item>
            <el-button type="primary" class="login-button" :loading="loading" @click="submit">登录</el-button>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="创建账号申请" name="register">
          <el-form :model="registerForm" label-position="top" @keyup.enter="submitRegister">
            <el-form-item label="学号">
              <el-input v-model="registerForm.student_no" placeholder="审核通过后作为登录账号" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="registerForm.password" type="password" show-password placeholder="至少6位，可自行设置" />
            </el-form-item>
            <el-form-item label="确认密码">
              <el-input v-model="registerForm.confirm_password" type="password" show-password placeholder="请再次输入密码" />
            </el-form-item>

            <div class="form-grid">
              <el-form-item
                v-for="field in registrationFields"
                :key="field.field_key"
                :label="field.required ? `${field.field_label}（必填）` : field.field_label"
                :class="{ 'full-field': field.field_key === 'name' }"
              >
                <el-select
                  v-if="field.field_type === 'select' && field.options?.length"
                  v-model="registerForm[field.field_key]"
                  filterable
                  clearable
                  style="width: 100%"
                  :placeholder="`请选择${field.field_label}`"
                >
                  <el-option v-for="option in field.options" :key="option" :label="option" :value="option" />
                </el-select>
                <el-input v-else v-model="registerForm[field.field_key]" :placeholder="field.required ? `请输入${field.field_label}` : '选填'" />
              </el-form-item>
            </div>

            <el-button type="primary" class="login-button" :loading="registerLoading" @click="submitRegister">提交申请</el-button>
            <p class="muted small">提交后需要管理员在后台同意，账号才会正式开通。</p>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../api'
import { useUserStore } from '../store/user'

const router = useRouter()
const store = useUserStore()
const loading = ref(false)
const registerLoading = ref(false)
const activeTab = ref('login')
const registrationFields = ref([])
const form = reactive({ username: '', password: '' })
const registerForm = reactive({
  student_no: '',
  password: '',
  confirm_password: ''
})

function ensureRegisterFormFields(fields) {
  fields.forEach((field) => {
    if (!(field.field_key in registerForm)) registerForm[field.field_key] = ''
  })
}

async function loadRegistrationConfig() {
  const data = await api.registrationConfig()
  registrationFields.value = data.fields || []
  ensureRegisterFormFields(registrationFields.value)
}

async function submit() {
  loading.value = true
  try {
    await store.login(form)
    router.push(store.user?.role === 'person' ? '/person/home' : '/dashboard')
  } finally {
    loading.value = false
  }
}

async function submitRegister() {
  const studentNo = registerForm.student_no.trim()
  if (!studentNo) {
    ElMessage.warning('请输入学号')
    return
  }
  if (!registerForm.password || registerForm.password.length < 6) {
    ElMessage.warning('密码至少6位')
    return
  }
  if (registerForm.password !== registerForm.confirm_password) {
    ElMessage.warning('两次密码不一致')
    return
  }
  for (const field of registrationFields.value) {
    if (field.required && !String(registerForm[field.field_key] || '').trim()) {
      ElMessage.warning(`请填写${field.field_label}`)
      return
    }
  }
  const payload = {
    student_no: studentNo,
    password: registerForm.password
  }
  registrationFields.value.forEach((field) => {
    payload[field.field_key] = String(registerForm[field.field_key] || '').trim()
  })
  registerLoading.value = true
  try {
    await api.register(payload)
    ElMessage.success('申请已提交，请等待管理员审核')
    form.username = studentNo
    form.password = ''
    Object.keys(registerForm).forEach((key) => {
      registerForm[key] = ''
    })
    ensureRegisterFormFields(registrationFields.value)
    activeTab.value = 'login'
  } finally {
    registerLoading.value = false
  }
}

onMounted(loadRegistrationConfig)
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #eef3f8;
}

.login-card {
  width: min(460px, calc(100vw - 32px));
}

.login-card h2 {
  margin: 0 0 8px;
}

.login-button {
  width: 100%;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.full-field {
  grid-column: 1 / -1;
}

.small {
  margin: 10px 0 0;
  font-size: 13px;
}

@media (max-width: 520px) {
  .form-grid {
    grid-template-columns: 1fr;
    gap: 0;
  }
}
</style>
