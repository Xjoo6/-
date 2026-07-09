<template>
  <div class="page">
    <div class="panel">
      <el-table :data="rows" border stripe>
        <el-table-column v-if="type === 'sync'" prop="sync_type" label="同步类型" />
        <el-table-column v-if="type === 'sync'" prop="source_table" label="来源表" />
        <el-table-column v-if="type === 'sync'" prop="target_module" label="影响模块" />
        <el-table-column v-if="type === 'sync'" prop="operation" label="操作" />
        <el-table-column v-if="type === 'sync'" prop="result" label="结果" />
        <el-table-column v-if="type === 'sync'" prop="sync_time" label="同步时间" />

        <el-table-column v-if="type === 'operation'" prop="operation_type" label="操作类型" />
        <el-table-column v-if="type === 'operation'" prop="operation_content" label="操作内容" />
        <el-table-column v-if="type === 'operation'" prop="ip_address" label="IP地址" />
        <el-table-column v-if="type === 'operation'" prop="result" label="结果" />
        <el-table-column v-if="type === 'operation'" prop="created_at" label="操作时间" />
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../../api'

const route = useRoute()
const rows = ref([])
const type = computed(() => route.meta.type)

async function load() {
  const data = type.value === 'sync' ? await api.syncLogs({ page_size: 100 }) : await api.operationLogs({ page_size: 100 })
  rows.value = data.items || []
}

watch(() => route.path, load)
onMounted(load)
</script>
