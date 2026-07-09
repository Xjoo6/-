<template>
  <CrudTable
    ref="tableRef"
    :columns="columns"
    :fields="fields"
    :list="api.listLocations"
    :create="api.createLocation"
    :update="api.updateLocation"
    :remove-api="api.deleteLocation"
    :batch-remove-api="api.batchDeleteLocations"
  >
    <template #toolbar>
      <ImportExportButtons
        :import-api="api.importLocations"
        :ai-import-api="api.importLocationsAi"
        :default-ai-prompt="defaultAiPrompt"
        export-url="/api/locations/export"
        @imported="tableRef?.load()"
      />
    </template>
  </CrudTable>
</template>

<script setup>
import { ref } from 'vue'
import CrudTable from '../../components/CrudTable.vue'
import ImportExportButtons from '../../components/ImportExportButtons.vue'
import { api } from '../../api'

const tableRef = ref(null)
const defaultAiPrompt = '请把Excel识别为检查地点数据。如果是类似3208的教室号，第一位是教学楼号数，第二位是楼层，最后两位是教室编号；教学楼号2表示二教，3表示三教；地点类型默认教室，状态默认启用。'

const columns = [
  { prop: 'location_name', label: '地点名称' },
  { prop: 'building', label: '所属教学楼' },
  { prop: 'floor', label: '楼层' },
  { prop: 'location_type', label: '地点类型' },
  { prop: 'status', label: '状态' },
  { prop: 'remark', label: '备注' }
]

const fields = [
  { prop: 'location_name', label: '地点名称' },
  { prop: 'building', label: '所属教学楼' },
  { prop: 'floor', label: '楼层' },
  { prop: 'location_type', label: '地点类型', type: 'select', options: ['教室', '机房', '实验室', '办公室'].map((item) => ({ label: item, value: item })) },
  { prop: 'status', label: '状态', type: 'select', default: 'enabled', options: [{ label: '启用', value: 'enabled' }, { label: '停用', value: 'disabled' }] },
  { prop: 'remark', label: '备注', type: 'textarea' }
]
</script>
