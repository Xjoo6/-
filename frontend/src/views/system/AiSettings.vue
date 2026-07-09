<template>
  <div class="page">
    <div class="status-panel">
      <div>
        <h3>AI 接入状态</h3>
        <p class="muted">
          配置后，“自动排班”里的 AI智能排班、AI补全排班会调用真实大模型；未配置时会自动回退为规则引擎模拟结果。
        </p>
      </div>
      <el-tag :type="status.configured ? 'success' : 'warning'" size="large">
        {{ status.configured ? '已接入真实 AI' : '未配置，当前为模拟模式' }}
      </el-tag>
    </div>

    <el-card shadow="never" class="config-card">
      <template #header>
        <div class="card-head">
          <span>大模型配置</span>
          <el-button @click="loadStatus">刷新状态</el-button>
        </div>
      </template>

      <el-alert
        type="info"
        show-icon
        :closable="false"
        class="tip"
        title="这里使用 OpenAI 兼容接口格式：/chat/completions。可以填写 OpenAI 官方地址，也可以填写兼容服务地址。"
      />

      <el-form label-position="top" class="form">
        <el-form-item label="API Key">
          <el-input
            v-model="form.api_key"
            type="password"
            show-password
            placeholder="留空表示不修改当前 Key"
          />
          <div v-if="status.api_key_masked" class="field-tip">当前 Key：{{ status.api_key_masked }}</div>
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="API Base">
            <el-input v-model="form.api_base" placeholder="https://api.openai.com/v1" />
          </el-form-item>
          <el-form-item label="排班模型">
            <el-input v-model="form.model" placeholder="例如 gpt-4o-mini" />
          </el-form-item>
          <el-form-item label="OCR/课表识别模型">
            <el-input v-model="form.ocr_model" placeholder="默认与排班模型一致" />
          </el-form-item>
          <el-form-item label="超时时间（秒）">
            <el-input-number v-model="form.timeout_seconds" :min="5" :max="300" style="width: 100%" />
          </el-form-item>
        </div>

        <div class="actions">
          <el-button type="primary" :loading="saving" @click="save">保存配置</el-button>
          <el-button :loading="testing" @click="testConnection">测试连接</el-button>
        </div>
      </el-form>
    </el-card>

    <el-card shadow="never" class="config-card">
      <template #header>怎么使用 AI 排班</template>
      <ol class="steps">
        <li>在本页填写 API Key、API Base 和模型名称，点击保存配置。</li>
        <li>点击测试连接，确认后端可以访问大模型接口。</li>
        <li>进入“自动排班”，排班方式选择“AI智能排班”或“AI补全排班”。</li>
        <li>填写 AI 特殊要求，例如“有课不排、尽量平均、某人不安排晚自习”。</li>
        <li>点击生成后，系统会先拿 AI 结果，再进行课表冲突、重复排班、最大次数等检测。</li>
      </ol>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../../api'

const saving = ref(false)
const testing = ref(false)
const status = reactive({
  configured: false,
  api_base: '',
  model: '',
  ocr_model: '',
  timeout_seconds: 60,
  api_key_masked: ''
})
const form = reactive({
  api_key: '',
  api_base: '',
  model: '',
  ocr_model: '',
  timeout_seconds: 60
})

function applyStatus(data) {
  Object.assign(status, data || {})
  form.api_key = ''
  form.api_base = status.api_base || 'https://api.openai.com/v1'
  form.model = status.model || 'gpt-4o-mini'
  form.ocr_model = status.ocr_model || form.model
  form.timeout_seconds = status.timeout_seconds || 60
}

async function loadStatus() {
  const data = await api.aiStatus()
  applyStatus(data)
}

async function save() {
  saving.value = true
  try {
    const payload = {
      api_base: form.api_base,
      model: form.model,
      ocr_model: form.ocr_model,
      timeout_seconds: form.timeout_seconds
    }
    if (form.api_key) payload.api_key = form.api_key
    const data = await api.updateAiConfig(payload)
    applyStatus(data)
    ElMessage.success('AI配置已保存')
  } finally {
    saving.value = false
  }
}

async function testConnection() {
  testing.value = true
  try {
    const data = await api.testAiConfig()
    applyStatus(data.status)
    ElMessage.success(data.result?.message || 'AI连接成功')
  } finally {
    testing.value = false
  }
}

onMounted(loadStatus)
</script>

<style scoped>
.status-panel {
  align-items: center;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  display: flex;
  justify-content: space-between;
  margin-bottom: 16px;
  padding: 18px;
}

.status-panel h3 {
  margin: 0 0 6px;
}

.muted,
.field-tip {
  color: #6b7280;
}

.config-card {
  margin-bottom: 16px;
}

.card-head {
  align-items: center;
  display: flex;
  justify-content: space-between;
}

.tip {
  margin-bottom: 16px;
}

.form-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
}

.actions {
  display: flex;
  gap: 10px;
}

.steps {
  line-height: 2;
  margin: 0;
  padding-left: 20px;
}

@media (max-width: 768px) {
  .status-panel,
  .card-head,
  .actions {
    align-items: stretch;
    flex-direction: column;
  }
}
</style>
