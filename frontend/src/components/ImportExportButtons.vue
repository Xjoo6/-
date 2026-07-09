<template>
  <div class="import-export">
    <el-upload
      v-if="importApi"
      :show-file-list="false"
      accept=".xlsx,.xls"
      :http-request="upload"
    >
      <el-button>导入Excel</el-button>
    </el-upload>
    <el-button v-if="aiImportApi" type="warning" plain @click="openAiImport">AI导入Excel</el-button>
    <el-button v-if="exportUrl" @click="download">导出Excel</el-button>

    <el-dialog v-model="aiVisible" title="AI导入Excel" width="640px">
      <el-alert
        type="info"
        show-icon
        :closable="false"
        class="tip"
        title="适合表头不固定、编码规则特殊的Excel。请用一句话告诉AI这些数据怎么理解。"
      />
      <el-form label-position="top">
        <el-form-item label="导入提示词">
          <el-input
            v-model="aiPrompt"
            type="textarea"
            :rows="5"
            placeholder="例如：3208第一位是教学楼号数，第二位是楼层，最后两位是教室编号；教学楼号3表示三教，地点类型都是教室。"
          />
        </el-form-item>
        <el-form-item label="Excel文件">
          <el-upload
            :auto-upload="false"
            :show-file-list="true"
            :limit="1"
            accept=".xlsx,.xls"
            :on-change="selectAiFile"
            :on-remove="removeAiFile"
          >
            <el-button>选择Excel</el-button>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="aiVisible = false">取消</el-button>
        <el-button type="primary" :loading="aiLoading" :disabled="!aiFile" @click="submitAiImport">开始AI导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { downloadFile } from '../utils/download'

const props = defineProps({
  importApi: Function,
  aiImportApi: Function,
  defaultAiPrompt: String,
  exportUrl: String
})
const emit = defineEmits(['imported'])
const aiVisible = ref(false)
const aiPrompt = ref('')
const aiFile = ref(null)
const aiLoading = ref(false)

async function upload(option) {
  const formData = new FormData()
  formData.append('file', option.file)
  const data = await props.importApi(formData)
  const parts = [`导入成功：${data.imported || 0} 条`]
  if (data.skipped) parts.push(`跳过重复：${data.skipped} 条`)
  if (data.failed) parts.push(`失败：${data.failed} 条`)
  ElMessage.success(parts.join('，'))
  emit('imported')
}

function download() {
  downloadFile(props.exportUrl)
}

function openAiImport() {
  aiPrompt.value = props.defaultAiPrompt || ''
  aiFile.value = null
  aiVisible.value = true
}

function selectAiFile(file) {
  aiFile.value = file.raw
}

function removeAiFile() {
  aiFile.value = null
}

async function submitAiImport() {
  aiLoading.value = true
  try {
    const formData = new FormData()
    formData.append('file', aiFile.value)
    formData.append('prompt', aiPrompt.value)
    const data = await props.aiImportApi(formData)
    const parts = [`AI识别：${data.recognized || 0} 条`, `导入成功：${data.imported || 0} 条`]
    if (data.skipped) parts.push(`跳过重复：${data.skipped} 条`)
    if (data.failed) parts.push(`失败：${data.failed} 条`)
    ElMessage.success(parts.join('，'))
    aiVisible.value = false
    emit('imported')
  } finally {
    aiLoading.value = false
  }
}
</script>

<style scoped>
.import-export {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.tip {
  margin-bottom: 14px;
}

@media (max-width: 760px) {
  .import-export,
  .import-export :deep(.el-upload),
  .import-export :deep(.el-button) {
    width: 100%;
  }
}
</style>
