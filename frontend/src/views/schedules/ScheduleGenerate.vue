<template>
  <div class="page">
    <div class="panel">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="排班任务名称">
            <el-input v-model="form.task_name" />
          </el-form-item>
          <el-form-item label="学期">
            <el-select v-model="selectedSemester" filterable placeholder="选择学期" style="width: 100%">
              <el-option v-for="item in semesterOptions" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>
          <el-form-item label="周次">
            <el-select
              v-model="selectedWeekId"
              clearable
              filterable
              placeholder="选择周次后自动带出日期"
              style="width: 100%"
              @change="applyWeek"
            >
              <el-option
                v-for="item in periodWeeks"
                :key="item.id"
                :label="`${item.semester} 第${item.week_no}周 ${item.start_date}~${item.end_date}`"
                :value="item.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="模板">
            <el-select v-model="form.template_id" filterable style="width: 100%">
              <el-option
                v-for="item in scheduleTemplates"
                :key="item.id"
                :label="`${item.template_name}（${templateTypeName(item.template_type)}）`"
                :value="item.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="排班方式">
            <el-select v-model="mode" style="width: 100%">
              <el-option
                v-for="item in modeOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="开始日期">
            <el-date-picker v-model="form.start_date" value-format="YYYY-MM-DD" disabled placeholder="由周次带出" style="width: 100%" />
          </el-form-item>
          <el-form-item label="结束日期">
            <el-date-picker v-model="form.end_date" value-format="YYYY-MM-DD" disabled placeholder="由周次带出" style="width: 100%" />
          </el-form-item>
          <el-form-item v-if="mode === 'manual'" label="任务类型">
            <el-select v-model="form.task_type" disabled style="width: 100%">
              <el-option label="工作安排" value="work" />
              <el-option label="值班表" value="duty" />
            </el-select>
          </el-form-item>
        </div>

        <el-alert
          v-if="isAiMode"
          class="ai-alert"
          :type="aiStatus?.configured ? 'success' : 'warning'"
          show-icon
          :closable="false"
        >
          <template #title>
            {{ aiStatus?.configured ? `已接入真实 AI：${aiStatus.model}` : 'AI未配置，当前会使用规则引擎模拟AI排班' }}
          </template>
          <template #default>
            <div class="ai-alert-content">
              <span>
                {{
                  aiStatus?.configured
                    ? `接口：${aiStatus.api_base}。AI生成后仍会进行课表、重复排班、最大次数等冲突检测。`
                    : '请到“系统管理 / AI配置”填写 API Key、API Base 和模型名称。'
                }}
              </span>
              <el-button size="small" type="primary" plain @click="$router.push('/ai-settings')">去配置 AI</el-button>
            </div>
          </template>
        </el-alert>

        <div v-if="mode !== 'manual'" class="participant-box">
          <div class="participant-head">
            <div>
              <strong>参与成员</strong>
              <span class="muted">按部门、按小组、指定人员三种方式都会作为自动排班候选人。</span>
            </div>
            <el-radio-group v-model="form.selection_type">
              <el-radio-button label="category">按部门</el-radio-button>
              <el-radio-button label="group">按小组</el-radio-button>
              <el-radio-button label="manual">指定人员</el-radio-button>
            </el-radio-group>
            <div class="participant-actions">
              <el-button size="small" type="primary" plain @click="selectAllCandidatePersons">一键全选参与人员</el-button>
              <el-button size="small" plain @click="clearSelectedPersons">清空指定人员</el-button>
            </div>
          </div>

          <div class="form-grid">
            <el-form-item v-if="form.selection_type === 'category'" label="选择部门/人员类别">
              <el-select v-model="form.category_id" filterable style="width: 100%">
                <el-option v-for="item in categories" :key="item.id" :label="item.category_name" :value="item.id" />
              </el-select>
            </el-form-item>
            <el-form-item v-if="form.selection_type === 'group'" label="选择小组">
              <el-select v-model="form.group_id" filterable style="width: 100%">
                <el-option
                  v-for="item in groups"
                  :key="item.id"
                  :label="`${item.group_name}（${item.member_count || 0}人）`"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item v-if="form.selection_type === 'manual'" label="指定候选人员">
              <el-select v-model="form.person_ids" multiple filterable collapse-tags collapse-tags-tooltip style="width: 100%">
                <el-option
                  v-for="item in enabledPersons"
                  :key="item.id"
                  :label="personOptionLabel(item)"
                  :value="item.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item v-if="mode !== 'manual'" label="AI特殊要求">
              <el-input
                v-model="form.special_requirements"
                type="textarea"
                placeholder="例如：有课不排、尽量平均分配、某人不要安排晚自习"
              />
            </el-form-item>
          </div>

          <div class="candidate-card">
            <div class="candidate-head">
              <strong>{{ candidateSummary }}</strong>
              <span class="muted">{{ candidateHint }}</span>
            </div>
            <div v-if="candidatePersons.length" class="candidate-tags">
              <el-tag v-for="item in candidatePersons.slice(0, 18)" :key="item.id" type="info">
                {{ item.name }} / {{ (item.task_types || []).join('、') || '未设置任务类型' }}
              </el-tag>
              <el-tag v-if="candidatePersons.length > 18" type="info">
                还有 {{ candidatePersons.length - 18 }} 人
              </el-tag>
            </div>
            <el-alert
              v-else
              type="warning"
              show-icon
              :closable="false"
              title="当前条件下没有识别到可参与排班的人员，请切换部门/小组，或指定人员。"
            />
          </div>
        </div>

        <div v-if="mode === 'manual'" class="manual-box">
          <div class="toolbar">
            <div>
              <strong>人工排班表格</strong>
              <span class="muted"> 按模板展开，点击空白名额选择该时间段空闲人员。</span>
            </div>
            <div class="toolbar-right">
              <el-button @click="loadManualTemplateItems">按模板刷新</el-button>
              <el-button @click="clearManualAssignments">清空已选人员</el-button>
            </div>
          </div>
          <el-alert
            v-if="selectedTemplate?.template_type === 'work'"
            class="manual-hint"
            type="info"
            show-icon
            :closable="false"
            title="工作安排模板只支持人工排班，规则自动排班和 AI 排班已自动隐藏。"
          />
          <el-empty v-if="!manualTemplateConfig" description="当前模板没有可用表格，请先在模板管理中保存表格设置。" />
          <div v-else-if="selectedTemplate?.template_type === 'work'" class="manual-table-wrap">
            <table class="manual-schedule-table exact-template-table">
              <thead>
                <tr>
                  <th class="manual-title" :colspan="manualTemplateConfig.columns.length">
                    {{ manualTemplateConfig.title }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, rowIndex) in manualTemplateConfig.rows" :key="row.id">
                  <td
                    v-for="(column, columnIndex) in manualTemplateConfig.columns"
                    v-show="!isManualWorkCellCovered(rowIndex, columnIndex)"
                    :key="column.id"
                    class="manual-exact-cell"
                    :rowspan="manualWorkCellSpan(rowIndex, columnIndex).rowspan"
                    :colspan="manualWorkCellSpan(rowIndex, columnIndex).colspan"
                    :style="{ width: `${column.width || 140}px` }"
                  >
                    <div v-if="isMemberInputColumn(column)" class="manual-fixed-text member-input-cell">
                      {{ column.label || '成员填写/上传' }}
                    </div>
                    <div v-else-if="!isBlankCell(workCellText(row, column))" class="manual-fixed-text">
                      {{ workCellText(row, column) }}
                    </div>
                    <button
                      v-else
                      type="button"
                      class="manual-person-slot exact-empty-slot"
                      :class="{ assigned: manualCellPeople(manualCellKey('work', row.id, column.id)).length }"
                      @click="openManualCell('work', row, column, rowIndex)"
                    >
                      <span>{{ manualCellPeopleText(manualCellKey('work', row.id, column.id)) || '点击选择' }}</span>
                      <small>{{ manualCellPeople(manualCellKey('work', row.id, column.id)).length || availableManualCount(cellContext('work', row, column, rowIndex)) }} 人{{ manualCellPeople(manualCellKey('work', row.id, column.id)).length ? '已选' : '空闲' }}</small>
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="manual-table-wrap">
            <table class="manual-schedule-table exact-template-table">
              <thead>
                <tr>
                  <th class="manual-title" :colspan="2 + manualTemplateConfig.columns.length">
                    {{ manualTemplateConfig.title || selectedTemplate?.template_name || '值班表' }}
                  </th>
                </tr>
                <tr>
                  <th>{{ manualTemplateConfig.corner_header || '' }}</th>
                  <th>{{ manualTemplateConfig.row_header || '时间段' }}</th>
                  <th v-for="column in manualTemplateConfig.columns" :key="column.id">{{ column.label }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, rowIndex) in manualTemplateConfig.rows" :key="row.id">
                  <td v-if="isDutyGroupStart(rowIndex)" :rowspan="dutyGroupRowspanForManual(rowIndex)" class="manual-group-cell">
                    {{ row.group }}
                  </td>
                  <td class="manual-slot-cell">{{ row.label }}</td>
                  <td v-for="column in manualTemplateConfig.columns" :key="column.id" class="manual-exact-cell">
                    <div v-if="!isBlankCell(dutyCellText(row, column))" class="manual-fixed-text">
                      {{ dutyCellText(row, column) }}
                    </div>
                    <button
                      v-else
                      type="button"
                      class="manual-person-slot exact-empty-slot"
                      :class="{ assigned: manualCellPeople(manualCellKey('duty', row.id, column.id)).length }"
                      @click="openManualCell('duty', row, column, rowIndex)"
                    >
                      <span>{{ manualCellPeopleText(manualCellKey('duty', row.id, column.id)) || '点击选择' }}</span>
                      <small>{{ manualCellPeople(manualCellKey('duty', row.id, column.id)).length || availableManualCount(cellContext('duty', row, column, rowIndex)) }} 人{{ manualCellPeople(manualCellKey('duty', row.id, column.id)).length ? '已选' : '空闲' }}</small>
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <el-collapse v-if="mode !== 'manual'" class="advanced-rules">
          <el-collapse-item title="高级排班规则" name="advanced">
            <div class="rule-template-bar">
              <el-select v-model="selectedRuleTemplateId" clearable filterable placeholder="选择规则模板" style="width: 260px" @change="applyRuleTemplate">
                <el-option v-for="item in ruleTemplates" :key="item.id" :label="item.rule_name" :value="item.id" />
              </el-select>
              <el-button @click="saveRuleTemplate">保存当前规则为模板</el-button>
              <el-button @click="loadRuleTemplates">刷新模板</el-button>
            </div>
            <div class="form-grid">
              <el-form-item label="每日最多次数">
                <el-input-number v-model="form.max_daily_count" :min="0" style="width: 100%" />
              </el-form-item>
              <el-form-item label="避免同日连续节次">
                <el-switch v-model="form.avoid_continuous_sections" active-text="开启" inactive-text="关闭" />
              </el-form-item>
              <el-form-item label="有课就不排">
                <el-switch v-model="form.strict_class_conflict" active-text="开启" inactive-text="关闭" />
              </el-form-item>
              <el-form-item label="能平均就平均">
                <el-switch v-model="form.balance_assignments" active-text="开启" inactive-text="关闭" />
              </el-form-item>
              <el-form-item label="没人值班则空缺">
                <el-switch v-model="form.skip_when_no_available" active-text="开启" inactive-text="关闭" />
              </el-form-item>
              <el-form-item label="空闲冲突多者优先">
                <el-switch v-model="form.prefer_busy_people" active-text="开启" inactive-text="关闭" />
              </el-form-item>
              <el-form-item label="指定优先人员">
                <el-select v-model="form.preferred_person_ids" multiple filterable clearable style="width: 100%">
                  <el-option v-for="item in candidatePersons" :key="item.id" :label="item.name" :value="item.id" />
                </el-select>
              </el-form-item>
              <el-form-item label="指定排除人员">
                <el-select v-model="form.excluded_person_ids" multiple filterable clearable style="width: 100%">
                  <el-option v-for="item in candidatePersons" :key="item.id" :label="item.name" :value="item.id" />
                </el-select>
              </el-form-item>
              <el-form-item label="晚自习排除人员">
                <el-select v-model="form.evening_excluded_person_ids" multiple filterable clearable style="width: 100%">
                  <el-option v-for="item in candidatePersons" :key="item.id" :label="item.name" :value="item.id" />
                </el-select>
              </el-form-item>
            </div>
          </el-collapse-item>
        </el-collapse>

        <el-button type="primary" :loading="loading" @click="generate">
          {{ mode === 'manual' ? '保存人工排班' : '生成排班' }}
        </el-button>
      </el-form>
    </div>

    <div v-if="task" class="panel result-panel">
      <div class="toolbar">
        <div>
          <strong>排班结果：{{ task.task_name }}</strong>
          <span class="muted"> 共 {{ results.length }} 条</span>
        </div>
        <div class="toolbar-right">
          <el-button @click="downloadExcel">导出Excel</el-button>
          <el-button v-if="task?.task_type === 'duty'" @click="downloadDutyExcel">导出值班表Excel</el-button>
          <el-button @click="downloadPdf">导出PDF</el-button>
          <el-button type="warning" @click="checkConflicts">冲突检测</el-button>
          <el-button type="success" @click="publish">确认发布</el-button>
        </div>
      </div>
      <el-alert v-if="conflicts.length" type="warning" show-icon :closable="false" title="存在冲突，请调整后再发布；仅空缺不影响发布" />
      <el-tabs v-model="activeTab" style="margin-top: 12px">
        <el-tab-pane label="值班表预览" name="duty">
          <el-alert title="点击值班表格子可以直接调整人员；调整后可点击“冲突检测”检查有课、重复，空缺会标记但不影响发布。" type="info" show-icon :closable="false" />
          <DutyTablePreview v-if="dutyTable" :data="dutyTable" @cell-click="openCellEdit" />
          <el-empty v-else description="暂无值班表预览" />
        </el-tab-pane>
        <el-tab-pane label="明细表" name="detail">
          <el-table :data="results" border stripe style="margin-top: 12px">
            <el-table-column prop="date" label="日期" width="110" />
            <el-table-column prop="weekday" label="星期" width="80" />
            <el-table-column prop="time_slot" label="时间段" />
            <el-table-column prop="position_name" label="岗位" />
            <el-table-column prop="person_name" label="人员" />
            <el-table-column prop="phone" label="手机号" />
            <el-table-column label="成员提交" min-width="180">
              <template #default="{ row }">
                <span v-if="!row.member_input_required" class="muted">无需提交</span>
                <div v-else>
                  <el-tag :type="row.member_input_submitted_at ? 'success' : 'warning'" size="small">
                    {{ row.member_input_submitted_at ? '已提交' : '未提交' }}
                  </el-tag>
                  <div v-if="row.member_input_content" class="submit-preview">{{ row.member_input_content }}</div>
                  <a v-if="row.member_input_file_url" :href="row.member_input_file_url" target="_blank">查看附件</a>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="conflict_status" label="状态" width="100" />
            <el-table-column prop="conflict_reason" label="冲突/空缺原因" min-width="220" />
            <el-table-column label="操作" width="100" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEdit(row)">调整</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog v-model="editVisible" title="人工调整排班" width="680px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="日期">
            <el-date-picker v-model="editForm.date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
          <el-form-item label="星期(1-7)">
            <el-input-number v-model="editForm.weekday" :min="1" :max="7" style="width: 100%" />
          </el-form-item>
          <el-form-item label="时间段">
            <el-input v-model="editForm.time_slot" />
          </el-form-item>
          <el-form-item label="开始节次">
            <el-input-number v-model="editForm.start_section" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="结束节次">
            <el-input-number v-model="editForm.end_section" :min="1" style="width: 100%" />
          </el-form-item>
          <el-form-item label="岗位">
            <el-input v-model="editForm.position_name" />
          </el-form-item>
          <el-form-item label="人员">
            <el-select v-model="editForm.person_id" clearable filterable style="width: 100%" @change="syncPhone">
              <el-option v-for="item in enabledPersons" :key="item.id" :label="personOptionLabel(item)" :value="item.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="手机号">
            <el-input v-model="editForm.phone" />
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model="editForm.remark" type="textarea" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存并刷新</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="cellPickerVisible" title="选择要调整的人员" width="520px">
      <el-table :data="cellRecords" border stripe>
        <el-table-column prop="person_name" label="人员" />
        <el-table-column prop="phone" label="手机号" />
        <el-table-column prop="conflict_status" label="状态" />
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button link type="primary" @click="editCellRecord(row)">调整</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <el-dialog v-model="manualPersonVisible" title="选择空闲人员" width="620px">
      <div v-if="manualTargetCell" class="manual-picker-head">
        <strong>{{ manualTargetCell.context.time_slot || manualTargetCell.context.position_name || '选择人员' }}</strong>
        <span class="muted">
          {{ manualTargetCell.context.weekday ? weekdayName(manualTargetCell.context.weekday) : '未设置星期' }}，
          第 {{ manualTargetCell.context.start_section || '-' }}-{{ manualTargetCell.context.end_section || '-' }} 节
        </span>
      </div>
      <div v-if="manualTargetSelectedPeople.length" class="manual-selected-list">
        <el-tag
          v-for="person in manualTargetSelectedPeople"
          :key="person.id"
          closable
          @close="removeManualPerson(person.id)"
        >
          {{ person.name }}{{ person.phone ? ` / ${person.phone}` : '' }}
        </el-tag>
      </div>
      <el-input v-model="manualPersonKeyword" placeholder="搜索姓名 / 手机号 / 学号" clearable style="margin-bottom: 12px" />
      <el-alert
        v-if="!availableManualPersons.length"
        type="warning"
        show-icon
        :closable="false"
        title="该时间段没有空闲人员。"
        style="margin-bottom: 12px"
      />
      <el-table :data="availableManualPersons" border stripe max-height="420">
        <el-table-column prop="name" label="姓名" />
        <el-table-column prop="phone" label="手机号" />
        <el-table-column prop="category_name" label="人员类别" />
        <el-table-column prop="student_no" label="学号" />
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="assignManualPerson(row)">选择</el-button>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button v-if="manualTargetSelectedPeople.length" type="danger" plain @click="clearManualPerson">清空该格</el-button>
        <el-button @click="manualPersonVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import DutyTablePreview from '../../components/DutyTablePreview.vue'
import { api } from '../../api'
import { downloadFile } from '../../utils/download'

const loading = ref(false)
const route = useRoute()
const mode = ref('rule')
const activeTab = ref('duty')
const templates = ref([])
const categories = ref([])
const groups = ref([])
const persons = ref([])
const groupMembers = ref([])
const weeks = ref([])
const selectedSemester = ref(localStorage.getItem('selected_semester') || '')
const selectedWeekId = ref(null)
const ruleTemplates = ref([])
const selectedRuleTemplateId = ref(null)
const task = ref(null)
const results = ref([])
const conflicts = ref([])
const dutyTable = ref(null)
const aiStatus = ref(null)
const editVisible = ref(false)
const cellPickerVisible = ref(false)
const cellRecords = ref([])
const currentResult = ref(null)
const editForm = reactive({})
const manualRows = ref([])
const manualTemplateItems = ref([])
const manualTemplateConfig = ref(null)
const manualAssignments = ref({})
const manualClassSchedules = ref([])
const manualPersonVisible = ref(false)
const manualTargetCell = ref(null)
const manualPersonKeyword = ref('')

const form = reactive({
  task_name: '第20周值班表',
  template_id: null,
  task_type: 'duty',
  start_date: '',
  end_date: '',
  week_id: null,
  semester: '',
  week_no: null,
  selection_type: 'category',
  category_id: null,
  group_id: null,
  person_ids: [],
  special_requirements: '',
  max_daily_count: 0,
  avoid_continuous_sections: false,
  strict_class_conflict: true,
  balance_assignments: true,
  skip_when_no_available: true,
  prefer_busy_people: true,
  preferred_person_ids: [],
  excluded_person_ids: [],
  evening_excluded_person_ids: []
})

const scheduleTemplates = computed(() => templates.value.filter((item) => ['work', 'duty'].includes(item.template_type)))
const selectedTemplate = computed(() => scheduleTemplates.value.find((item) => item.id === form.template_id))
const modeOptions = computed(() => {
  if (selectedTemplate.value?.template_type === 'work') {
    return [{ label: '人工排班', value: 'manual' }]
  }
  return [
    { label: '人工排班', value: 'manual' },
    { label: '规则自动排班', value: 'rule' },
    { label: 'AI智能排班', value: 'ai' },
    { label: 'AI补全排班', value: 'ai_fill' }
  ]
})
const enabledPersons = computed(() => persons.value.filter((item) => item.status === 'enabled'))
const isAiMode = computed(() => mode.value === 'ai' || mode.value === 'ai_fill')
const semesterOptions = computed(() =>
  [...new Set(weeks.value.map((item) => item.semester).filter(Boolean))].sort().reverse()
)

const periodWeeks = computed(() => {
  return weeks.value
    .filter((item) => !selectedSemester.value || item.semester === selectedSemester.value)
    .sort((a, b) => {
    const aDate = a.start_date || ''
    const bDate = b.start_date || ''
    if (aDate !== bDate) return aDate.localeCompare(bDate)
    if ((a.semester || '') !== (b.semester || '')) return String(a.semester || '').localeCompare(String(b.semester || ''))
    return Number(a.week_no || 0) - Number(b.week_no || 0)
  })
})

const candidatePersons = computed(() => {
  if (mode.value === 'manual') return enabledPersons.value
  if (form.selection_type === 'category') {
    return enabledPersons.value.filter((item) => !form.category_id || item.category_id === form.category_id)
  }
  if (form.selection_type === 'manual') {
    const selected = new Set(form.person_ids || [])
    return enabledPersons.value.filter((item) => selected.has(item.id))
  }
  if (form.selection_type === 'group') {
    const memberIds = new Set(groupMembers.value.map((item) => item.person_id))
    return enabledPersons.value.filter((item) => memberIds.has(item.id))
  }
  return enabledPersons.value
})

const candidateSummary = computed(() => {
  if (form.selection_type === 'category') {
    const category = categories.value.find((item) => item.id === form.category_id)
    return `已识别候选人员 ${candidatePersons.value.length} 人（${category?.category_name || '全部部门'}）`
  }
  if (form.selection_type === 'group') {
    const group = groups.value.find((item) => item.id === form.group_id)
    return `已识别候选人员 ${candidatePersons.value.length} 人（${group?.group_name || '未选择小组'}）`
  }
  return `已识别候选人员 ${candidatePersons.value.length} 人（指定人员）`
})

const candidateHint = computed(() => {
  if (!candidatePersons.value.length) return '生成前会被拦截，避免空结果。'
  return '生成时还会继续排除有课、停用、超过最大任务次数、任务类型不匹配的人员。'
})

const manualWeekdays = computed(() => {
  const weekdayValues = [...new Set(manualRows.value.map((row) => row.weekday).filter((value) => value || value === 0))]
  const values = weekdayValues.length ? weekdayValues.sort((a, b) => a - b) : [1, 2, 3, 4, 5]
  return values.map((value) => ({ value, label: weekdayName(value) }))
})

const manualTableRows = computed(() => {
  const map = new Map()
  manualRows.value.forEach((row) => {
    if (!map.has(row.slot_key)) {
      map.set(row.slot_key, {
        key: row.slot_key,
        time_slot: row.time_slot,
        start_section: row.start_section,
        end_section: row.end_section,
        position_name: row.position_name,
        location_name: row.location_name,
        sort_order: row.sort_order || 0
      })
    }
  })
  return [...map.values()].sort((a, b) => {
    const startDiff = Number(a.start_section || 99) - Number(b.start_section || 99)
    if (startDiff) return startDiff
    const sortDiff = Number(a.sort_order || 0) - Number(b.sort_order || 0)
    if (sortDiff) return sortDiff
    return String(a.position_name || '').localeCompare(String(b.position_name || ''))
  })
})

const availableManualPersons = computed(() => {
  if (!manualTargetCell.value) return []
  const keyword = manualPersonKeyword.value.trim().toLowerCase()
  return manualCandidatePersons(manualTargetCell.value.context, manualTargetCell.value.key).filter((person) => {
    if (!keyword) return true
    return [person.name, person.phone, person.student_no, person.category_name]
      .some((value) => String(value || '').toLowerCase().includes(keyword))
  })
})

const manualTargetSelectedPeople = computed(() => {
  if (!manualTargetCell.value) return []
  return manualCellPeople(manualTargetCell.value.key)
})

function templateTypeName(type) {
  return type === 'duty' ? '值班表' : type === 'work' ? '工作安排' : '巡检'
}

function personOptionLabel(person) {
  const category = person.category_name || ''
  const phone = person.phone || ''
  return `${person.name}${category ? ` / ${category}` : ''}${phone ? ` / ${phone}` : ''}`
}

function weekdayName(value) {
  const names = {
    0: '任务',
    1: '周一',
    2: '周二',
    3: '周三',
    4: '周四',
    5: '周五',
    6: '周六',
    7: '周日'
  }
  return names[Number(value)] || `周${value}`
}

async function selectAllCandidatePersons() {
  if (form.selection_type === 'group') {
    await loadGroupMembers(form.group_id)
  }
  const ids = candidatePersons.value.map((item) => item.id)
  form.selection_type = 'manual'
  form.person_ids = ids
  ElMessage.success(`已全选 ${ids.length} 名参与人员`)
}

function clearSelectedPersons() {
  form.selection_type = 'manual'
  form.person_ids = []
}

function addDays(dateString, days) {
  if (!dateString) return ''
  const date = new Date(`${dateString}T00:00:00`)
  date.setDate(date.getDate() + days)
  return date.toISOString().slice(0, 10)
}

function findTodayWeek(items) {
  const today = new Date()
  return items.find((week) => {
    if (!week.start_date || !week.end_date) return false
    const start = new Date(`${week.start_date}T00:00:00`)
    const end = new Date(`${week.end_date}T23:59:59`)
    return today >= start && today <= end
  })
}

function selectDefaultTemplate() {
  const dutyTemplate = scheduleTemplates.value.find((item) => item.template_type === 'duty')
  form.template_id = dutyTemplate?.id || scheduleTemplates.value[0]?.id || null
}

function selectDefaultCategory() {
  const categoryWithPeople = categories.value.find((category) =>
    persons.value.some((person) => person.status === 'enabled' && person.category_id === category.id)
  )
  form.category_id = categoryWithPeople?.id || categories.value[0]?.id || null
}

async function loadGroupMembers(groupId) {
  groupMembers.value = []
  if (!groupId) return
  groupMembers.value = await api.listGroupMembers(groupId)
}

async function loadAiStatus() {
  try {
    aiStatus.value = await api.aiStatus()
  } catch {
    aiStatus.value = null
  }
}

watch(
  () => form.group_id,
  (groupId) => {
    if (form.selection_type === 'group') loadGroupMembers(groupId)
  }
)

watch(
  () => form.selection_type,
  (type) => {
    if (type === 'group') loadGroupMembers(form.group_id)
  }
)

watch(
  () => form.template_id,
  async () => {
    const template = selectedTemplate.value
    if (template) {
      form.task_type = template.template_type
      if (template.template_type === 'work') mode.value = 'manual'
    }
    if (mode.value === 'manual') await loadManualTemplateItems()
  }
)

watch(
  () => mode.value,
  async (value) => {
    if (selectedTemplate.value?.template_type === 'work' && value !== 'manual') {
      mode.value = 'manual'
      return
    }
    if (value === 'manual') await loadManualTemplateItems()
  }
)

watch(selectedSemester, async (semester) => {
  if (semester) localStorage.setItem('selected_semester', semester)
  else localStorage.removeItem('selected_semester')
  const current = periodWeeks.value.find((item) => item.id === selectedWeekId.value)
  if (current) return
  const week = periodWeeks.value.find((item) => item.is_current) || findTodayWeek(periodWeeks.value) || periodWeeks.value[0]
  selectedWeekId.value = week?.id || null
  if (week) await applyWeek(week.id)
})

async function loadManualClassSchedules() {
  if (!form.semester || !form.week_no) {
    manualClassSchedules.value = []
    return
  }
  const data = await api.listClassSchedules({ semester: form.semester, week_no: form.week_no, page_size: 5000 })
  manualClassSchedules.value = data.items || []
}

function blankManualRow(item = {}, index = 0) {
  const weekday = item.weekday || 0
  const locationText = item.location_name ? `地点：${item.location_name}` : ''
  const remarkText = item.remark || ''
  return {
    uid: `${item.id || 'custom'}-${index}-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    template_item_id: item.id || null,
    slot_key: manualSlotKey(item),
    date: item.date || (weekday ? addDays(form.start_date, weekday - 1) : form.start_date || ''),
    weekday,
    time_slot: item.time_slot || '',
    start_section: item.start_section || null,
    end_section: item.end_section || null,
    position_name: item.item_name || '任务',
    location_name: item.location_name || '',
    required_task_type: item.required_task_type || '',
    category_id: item.category_id || null,
    group_id: item.group_id || null,
    sort_order: item.sort_order || 0,
    person_id: null,
    person_name: '',
    phone: '',
    remark: [locationText, remarkText].filter(Boolean).join('；')
  }
}

function manualSlotKey(item = {}) {
  return [
    item.item_name || '任务',
    item.location_name || '',
    item.time_slot || '',
    item.start_section || '',
    item.end_section || ''
  ].join('|')
}

async function loadManualTemplateItems() {
  if (!form.template_id) {
    manualTemplateItems.value = []
    manualRows.value = []
    manualTemplateConfig.value = null
    return
  }
  const template = selectedTemplate.value
  manualTemplateItems.value = await api.listTemplateItems(form.template_id)
  manualTemplateConfig.value = template?.template_type === 'work'
    ? await api.getWorkConfig(form.template_id)
    : await api.getDutyConfig(form.template_id)
  manualAssignments.value = {}
  rebuildManualRows()
  await loadManualClassSchedules()
}

function rebuildManualRows() {
  manualRows.value = []
  manualTemplateItems.value.forEach((item) => {
    const count = Math.max(Number(item.need_people || 1), 1)
    for (let index = 0; index < count; index += 1) {
      manualRows.value.push(blankManualRow(item, index))
    }
  })
}

async function applyWeek(weekId) {
  const week = periodWeeks.value.find((item) => item.id === weekId)
  form.week_id = week?.id || null
  form.semester = week?.semester || ''
  form.week_no = week?.week_no || null
  form.start_date = week?.start_date || ''
  form.end_date = week?.end_date || ''
  if (week) {
    form.task_name = `${week.semester} 第${week.week_no}周值班表`
    manualAssignments.value = {}
    manualRows.value.forEach((row) => {
      row.date = row.weekday ? addDays(week.start_date, row.weekday - 1) : week.start_date
    })
    await loadManualClassSchedules()
  }
}

function addManualRow() {
  manualRows.value.push(blankManualRow())
}

function addCommonDutyRows() {
  const slots = [
    ['第一二节', 1, 2],
    ['第三四节', 3, 4],
    ['第七八节', 7, 8],
    ['第九十节', 9, 10],
    ['晚自习', 12, 13]
  ]
  for (let weekday = 1; weekday <= 5; weekday += 1) {
    slots.forEach(([timeSlot, start, end]) => {
      manualRows.value.push({
        ...blankManualRow(),
        date: addDays(form.start_date, weekday - 1),
        weekday,
        time_slot: timeSlot,
        start_section: start,
        end_section: end
      })
    })
  }
}

function copyManualRow(row) {
  manualRows.value.push({ ...row })
}

function syncManualPhone(row) {
  const person = persons.value.find((item) => item.id === row.person_id)
  row.phone = person?.phone || ''
}

function isBlankCell(value) {
  return String(value ?? '').trim() === ''
}

function workCellText(row, column) {
  return row?.cells?.[column.id] ?? ''
}

function dutyCellText(row, column) {
  return manualTemplateConfig.value?.cells?.[row.id]?.[column.id] ?? ''
}

function manualWorkCellRange(merge) {
  const rows = manualTemplateConfig.value?.rows || []
  const columns = manualTemplateConfig.value?.columns || []
  const row = rows.findIndex((item) => item.id === merge.row_id)
  const column = columns.findIndex((item) => item.id === merge.column_id)
  return {
    startRow: row,
    endRow: row + Number(merge.rowspan || 1) - 1,
    startColumn: column,
    endColumn: column + Number(merge.colspan || 1) - 1
  }
}

function manualWorkMergeAt(rowIndex, columnIndex) {
  return (manualTemplateConfig.value?.merges || []).find((merge) => {
    const range = manualWorkCellRange(merge)
    return rowIndex >= range.startRow &&
      rowIndex <= range.endRow &&
      columnIndex >= range.startColumn &&
      columnIndex <= range.endColumn
  })
}

function isManualWorkCellCovered(rowIndex, columnIndex) {
  const merge = manualWorkMergeAt(rowIndex, columnIndex)
  if (!merge) return false
  const range = manualWorkCellRange(merge)
  return rowIndex !== range.startRow || columnIndex !== range.startColumn
}

function manualWorkCellSpan(rowIndex, columnIndex) {
  const merge = manualWorkMergeAt(rowIndex, columnIndex)
  if (!merge) return { rowspan: 1, colspan: 1 }
  const range = manualWorkCellRange(merge)
  if (rowIndex !== range.startRow || columnIndex !== range.startColumn) {
    return { rowspan: 1, colspan: 1 }
  }
  return {
    rowspan: Number(merge.rowspan || 1),
    colspan: Number(merge.colspan || 1)
  }
}

function manualCellKey(kind, rowId, columnId) {
  return `${kind}:${rowId}:${columnId}`
}

function manualCellPeople(key) {
  return manualAssignments.value[key]?.people || []
}

function manualCellPeopleText(key) {
  return manualCellPeople(key).map((person) => person.name).join('\n')
}

function ensureManualAssignment(key, context) {
  if (!manualAssignments.value[key]) {
    manualAssignments.value[key] = { context, people: [] }
  } else {
    manualAssignments.value[key].context = context
  }
  return manualAssignments.value[key]
}

function inferWeekdayFromText(value) {
  const text = String(value || '')
  const map = [
    ['周一', 1], ['星期一', 1],
    ['周二', 2], ['星期二', 2],
    ['周三', 3], ['星期三', 3],
    ['周四', 4], ['星期四', 4],
    ['周五', 5], ['星期五', 5],
    ['周六', 6], ['星期六', 6],
    ['周日', 7], ['周天', 7], ['星期日', 7], ['星期天', 7]
  ]
  return map.find(([label]) => text.includes(label))?.[1] || null
}

function inferSectionsFromText(value) {
  const text = String(value || '')
  const patterns = [
    [/第一二节|第1[、-]?2节|1[、-]2节/, [1, 2]],
    [/第三四节|第3[、-]?4节|3[、-]4节/, [3, 4]],
    [/第五六节|第5[、-]?6节|5[、-]6节/, [5, 6]],
    [/第七八节|第7[、-]?8节|7[、-]8节/, [7, 8]],
    [/第九十节|第9[、-]?10节|9[、-]10节/, [9, 10]],
    [/晚自习|第十二十三节|第12[、-]?13节|12[、-]13节/, [12, 13]]
  ]
  return patterns.find(([pattern]) => pattern.test(text))?.[1] || [null, null]
}

function rowText(row) {
  if (!row?.cells || !manualTemplateConfig.value?.columns) return ''
  return manualTemplateConfig.value.columns.map((column) => row.cells[column.id] || '').join(' ')
}

function isMemberInputColumn(column) {
  return Boolean(column?.member_input)
}

function rowRequiresMemberInput(row) {
  return Boolean(manualTemplateConfig.value?.columns?.some((column) => column.member_input && !isBlankCell(row?.cells?.[column.id])))
    || Boolean(manualTemplateConfig.value?.columns?.some((column) => column.member_input))
}

function cellContext(kind, row, column, rowIndex = 0) {
  if (kind === 'duty') {
    return {
      kind,
      key: manualCellKey(kind, row.id, column.id),
      date: column.weekday ? addDays(form.start_date, column.weekday - 1) : form.start_date,
      weekday: column.weekday || null,
      time_slot: row.time_slot || row.label || '',
      start_section: row.start_section || null,
      end_section: row.end_section || null,
      position_name: row.position_name || row.label || '值班',
      remark: ''
    }
  }
  const fullText = `${column.label || ''} ${rowText(row)}`
  const weekday = inferWeekdayFromText(fullText)
  const [startSection, endSection] = inferSectionsFromText(fullText)
  return {
    kind,
    key: manualCellKey(kind, row.id, column.id),
    date: weekday ? addDays(form.start_date, weekday - 1) : form.start_date,
    weekday,
    time_slot: startSection ? `第${startSection}-${endSection}节` : '',
    start_section: startSection,
    end_section: endSection,
      position_name: column.label || `第${rowIndex + 1}行`,
      remark: `工作模板单元格：第${rowIndex + 1}行 / ${column.label || ''} [cell:${row.id}:${column.id}]`,
      member_input_required: rowRequiresMemberInput(row)
    }
}

function isDutyGroupStart(index) {
  const rows = manualTemplateConfig.value?.rows || []
  if (index === 0) return true
  return (rows[index]?.group || '') !== (rows[index - 1]?.group || '')
}

function dutyGroupRowspanForManual(index) {
  const rows = manualTemplateConfig.value?.rows || []
  const group = rows[index]?.group || ''
  let count = 0
  for (let cursor = index; cursor < rows.length; cursor += 1) {
    if ((rows[cursor]?.group || '') !== group) break
    count += 1
  }
  return count || 1
}

function manualCellRows(slotKey, weekday) {
  return manualRows.value
    .filter((row) => row.slot_key === slotKey && Number(row.weekday) === Number(weekday))
    .sort((a, b) => String(a.uid).localeCompare(String(b.uid)))
}

function sameManualSlot(left, right) {
  return (
    Number(left.weekday || 0) === Number(right.weekday || 0) &&
    String(left.date || '') === String(right.date || '') &&
    String(left.time_slot || '') === String(right.time_slot || '') &&
    Number(left.start_section || 0) === Number(right.start_section || 0) &&
    Number(left.end_section || 0) === Number(right.end_section || 0)
  )
}

function hasManualClassConflict(personId, row) {
  if (!personId || !row.weekday || !row.start_section || !row.end_section) return false
  return manualClassSchedules.value.some((schedule) => (
    Number(schedule.person_id) === Number(personId) &&
    Number(schedule.weekday) === Number(row.weekday) &&
    Number(schedule.start_section) <= Number(row.end_section) &&
    Number(schedule.end_section) >= Number(row.start_section)
  ))
}

function hasManualSameSlotConflict(personId, row) {
  return Object.entries(manualAssignments.value).some(([key, assignment]) => {
    if (key === row.key) return false
    if (!sameManualSlot(assignment.context || {}, row)) return false
    return (assignment.people || []).some((person) => Number(person.id) === Number(personId))
  })
}

function fitsManualTemplateRequirement(person, row) {
  if (row.category_id && Number(person.category_id) !== Number(row.category_id)) return false
  if (!row.required_task_type) return true
  const taskTypes = person.task_types || []
  if (taskTypes.includes(row.required_task_type)) return true
  return row.required_task_type !== '安检' &&
    row.required_task_type !== '视频监考' &&
    row.required_task_type !== '设备检查' &&
    taskTypes.includes('听安排')
}

function manualCandidatePersons(row, cellKey = '') {
  return enabledPersons.value.filter((person) => {
    if (!fitsManualTemplateRequirement(person, row)) return false
    if (manualCellPeople(cellKey).some((item) => Number(item.id) === Number(person.id))) return false
    if (hasManualClassConflict(person.id, row)) return false
    if (hasManualSameSlotConflict(person.id, row)) return false
    return true
  })
}

function availableManualCount(row) {
  return manualCandidatePersons(row, row.key).length
}

async function openManualCell(kind, row, column, rowIndex) {
  if (!form.semester || !form.week_no) {
    ElMessage.warning('请先选择排班周期，系统才能判断该时间段谁有课。')
    return
  }
  await loadManualClassSchedules()
  const context = cellContext(kind, row, column, rowIndex)
  ensureManualAssignment(context.key, context)
  manualTargetCell.value = { key: context.key, context }
  manualPersonKeyword.value = ''
  manualPersonVisible.value = true
}

function assignManualPerson(person) {
  if (!manualTargetCell.value) return
  const assignment = ensureManualAssignment(manualTargetCell.value.key, manualTargetCell.value.context)
  if (!assignment.people.some((item) => Number(item.id) === Number(person.id))) {
    assignment.people.push({
      id: person.id,
      name: person.name,
      phone: person.phone || '',
      college: person.college || '',
      class_name: person.class_name || '',
      student_no: person.student_no || ''
    })
  }
}

function clearManualPerson() {
  if (!manualTargetCell.value) return
  manualAssignments.value[manualTargetCell.value.key].people = []
}

function removeManualPerson(personId) {
  if (!manualTargetCell.value) return
  const assignment = manualAssignments.value[manualTargetCell.value.key]
  if (!assignment) return
  assignment.people = assignment.people.filter((person) => Number(person.id) !== Number(personId))
}

function clearManualAssignments() {
  manualAssignments.value = {}
}

async function generate() {
  const selectedTemplate = scheduleTemplates.value.find((item) => item.id === form.template_id)
  if (!selectedTemplate) {
    ElMessage.warning('请选择工作安排模板或值班表模板；巡检模板请到“巡检任务”页面生成。')
    return
  }
  if (selectedTemplate.template_type === 'work' && mode.value !== 'manual') {
    mode.value = 'manual'
    ElMessage.warning('工作安排模板只能使用人工排班。')
    return
  }
  form.task_type = selectedTemplate.template_type
  if (!form.week_id || !form.semester || !form.week_no || !form.start_date) {
    ElMessage.warning('请先选择周次，系统会按该周课表避开有课时间。')
    return
  }
  if (mode.value !== 'manual') {
    if (form.selection_type === 'group') {
      await loadGroupMembers(form.group_id)
    }
    if (!candidatePersons.value.length) {
      ElMessage.warning('当前条件下没有识别到候选人员，请调整部门、小组或指定人员。')
      return
    }
  }

  loading.value = true
  try {
    if (mode.value === 'manual') {
      const saved = await generateManual()
      if (!saved) return
    } else {
      const handler = mode.value === 'ai' ? api.aiGenerate : mode.value === 'ai_fill' ? api.aiFill : api.ruleGenerate
      const data = await handler({ ...form })
      task.value = data.task
      results.value = data.results
      conflicts.value = data.conflicts || []
      dutyTable.value = data.task?.task_type === 'duty' ? await api.dutyTable(data.task.id) : null
    }
    activeTab.value = task.value?.task_type === 'duty' ? 'duty' : 'detail'
      const successText = mode.value === 'ai'
        ? (aiStatus.value?.configured ? 'AI排班生成成功' : 'AI未配置，已使用规则引擎模拟生成')
        : mode.value === 'ai_fill'
          ? (aiStatus.value?.configured ? 'AI补全排班生成成功' : 'AI未配置，已使用规则引擎模拟补全')
          : mode.value === 'manual'
            ? '人工排班已保存'
            : '生成成功'
      ElMessage.success(successText)
  } finally {
    loading.value = false
  }
}

async function generateManual() {
  if (!manualTemplateConfig.value) {
    await loadManualTemplateItems()
  }
  const selectedResults = Object.values(manualAssignments.value).flatMap((assignment) =>
    (assignment.people || []).map((person) => ({
      date: assignment.context.date,
      weekday: assignment.context.weekday,
      time_slot: assignment.context.time_slot,
      start_section: assignment.context.start_section,
      end_section: assignment.context.end_section,
      position_name: assignment.context.position_name,
      person_id: person.id,
      phone: person.phone,
      remark: assignment.context.remark,
      member_input_required: assignment.context.member_input_required
    }))
  )
  if (!selectedResults.length) {
    ElMessage.warning('请先点击模板空白格选择人员。')
    return false
  }
  const created = await api.manualSchedule({
    task_name: form.task_name,
    template_id: form.template_id,
    task_type: form.task_type,
    start_date: form.start_date,
    end_date: form.end_date,
    week_id: form.week_id,
    semester: form.semester,
    week_no: form.week_no,
    results: selectedResults
  })
  task.value = created
  await refreshSchedule()
  const data = await api.checkScheduleConflict({ task_id: created.id })
  conflicts.value = data.conflicts || []
  await refreshSchedule()
  return true
}

async function publish() {
  await api.publishSchedule(task.value.id)
  ElMessage.success('发布成功')
}

async function refreshSchedule() {
  if (!task.value?.id) return
  results.value = await api.scheduleResults(task.value.id)
  dutyTable.value = task.value.task_type === 'duty' ? await api.dutyTable(task.value.id) : null
}

function openEdit(row) {
  currentResult.value = row
  Object.assign(editForm, {
    date: row.date,
    weekday: row.weekday,
    time_slot: row.time_slot,
    start_section: row.start_section,
    end_section: row.end_section,
    position_name: row.position_name,
    person_id: row.person_id,
    phone: row.phone,
    remark: row.remark
  })
  editVisible.value = true
}

function openCellEdit(cell) {
  const validRecords = (cell.records || []).filter((item) => item.id)
  if (!validRecords.length) {
    ElMessage.warning('这个格子暂无可调整的排班记录')
    return
  }
  if (validRecords.length === 1) {
    editCellRecord(validRecords[0])
    return
  }
  cellRecords.value = validRecords
  cellPickerVisible.value = true
}

async function editCellRecord(record) {
  cellPickerVisible.value = false
  const row = results.value.find((item) => item.id === record.id)
  if (row) {
    openEdit(row)
    return
  }
  await refreshSchedule()
  const refreshed = results.value.find((item) => item.id === record.id)
  if (refreshed) openEdit(refreshed)
}

function syncPhone(personId) {
  const person = persons.value.find((item) => item.id === personId)
  editForm.phone = person?.phone || ''
}

async function saveEdit() {
  await api.updateScheduleResult(currentResult.value.id, editForm)
  ElMessage.success('调整已保存')
  editVisible.value = false
  await refreshSchedule()
  await api.checkScheduleConflict({ task_id: task.value.id })
  await refreshSchedule()
}

async function checkConflicts() {
  const data = await api.checkScheduleConflict({ task_id: task.value.id })
  conflicts.value = data.conflicts || []
  await refreshSchedule()
  if (data.count) {
    ElMessage.warning(`发现 ${data.count} 条冲突`)
    activeTab.value = 'detail'
  } else {
    ElMessage.success('未发现阻断发布的冲突')
  }
}

function currentRuleConfig() {
  return {
    max_daily_count: form.max_daily_count,
    avoid_continuous_sections: form.avoid_continuous_sections,
    strict_class_conflict: form.strict_class_conflict,
    balance_assignments: form.balance_assignments,
    skip_when_no_available: form.skip_when_no_available,
    prefer_busy_people: form.prefer_busy_people,
    preferred_person_ids: form.preferred_person_ids,
    excluded_person_ids: form.excluded_person_ids,
    evening_excluded_person_ids: form.evening_excluded_person_ids
  }
}

async function loadRuleTemplates() {
  const data = await api.listRuleTemplates({ page_size: 200 })
  ruleTemplates.value = data.items || []
}

function applyRuleTemplate(templateId) {
  const template = ruleTemplates.value.find((item) => item.id === templateId)
  if (!template) return
  const config = template.rule_config || {}
  form.max_daily_count = config.max_daily_count || 0
  form.avoid_continuous_sections = Boolean(config.avoid_continuous_sections)
  form.strict_class_conflict = config.strict_class_conflict ?? true
  form.balance_assignments = config.balance_assignments ?? true
  form.skip_when_no_available = config.skip_when_no_available ?? true
  form.prefer_busy_people = config.prefer_busy_people ?? true
  form.preferred_person_ids = config.preferred_person_ids || []
  form.excluded_person_ids = config.excluded_person_ids || []
  form.evening_excluded_person_ids = config.evening_excluded_person_ids || []
  ElMessage.success('规则模板已套用')
}

async function saveRuleTemplate() {
  const name = window.prompt('请输入规则模板名称', '普通周值班规则')
  if (!name) return
  await api.createRuleTemplate({
    rule_name: name,
    description: '从自动排班页面保存',
    rule_config: currentRuleConfig(),
    status: 'enabled'
  })
  ElMessage.success('规则模板已保存')
  await loadRuleTemplates()
}

function downloadExcel() {
  downloadFile(`/api/schedules/${task.value.id}/export-excel`, `schedule_${task.value.id}.xlsx`)
}

function downloadDutyExcel() {
  downloadFile(`/api/schedules/${task.value.id}/export-duty-excel`, `duty_table_${task.value.id}.xlsx`)
}

function downloadPdf() {
  downloadFile(`/api/schedules/${task.value.id}/export-pdf`, `schedule_${task.value.id}.pdf`)
}

onMounted(async () => {
  templates.value = (await api.listTemplates({ page_size: 200 })).items || []
  categories.value = (await api.listCategories({ page_size: 200 })).items || []
  groups.value = (await api.listGroups({ page_size: 200 })).items || []
  persons.value = (await api.listPersons({ page_size: 500 })).items || []
  weeks.value = (await api.listSemesterWeeks({ page_size: 100, status: 'enabled' })).items || []
  if (selectedSemester.value && !semesterOptions.value.includes(selectedSemester.value)) {
    selectedSemester.value = ''
  }
  await loadRuleTemplates()
  await loadAiStatus()
  selectDefaultTemplate()
  selectDefaultCategory()
  form.group_id = groups.value[0]?.id || null
  await loadGroupMembers(form.group_id)
  const queryWeekId = Number(route.query.week_id || 0)
  const queryWeek = weeks.value.find((item) => Number(item.id) === queryWeekId)
  if (queryWeek?.semester) selectedSemester.value = queryWeek.semester
  if (!selectedSemester.value && semesterOptions.value.length) {
    const current = weeks.value.find((item) => item.is_current) || findTodayWeek(weeks.value)
    selectedSemester.value = current?.semester || semesterOptions.value[0]
  }
  const currentWeek = periodWeeks.value.find((item) => Number(item.id) === queryWeekId) ||
    periodWeeks.value.find((item) => item.is_current) ||
    findTodayWeek(periodWeeks.value) ||
    periodWeeks.value[0]
  if (currentWeek) {
    selectedWeekId.value = currentWeek.id
    await applyWeek(currentWeek.id)
  }
})
</script>

<style scoped>
.result-panel,
.manual-box {
  margin-top: 16px;
}

.participant-box,
.candidate-card {
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  margin-bottom: 16px;
  padding: 12px;
}

.participant-head,
.candidate-head {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: space-between;
  margin-bottom: 10px;
}

.candidate-card {
  background: #fff;
  margin-bottom: 0;
}

.candidate-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.advanced-rules {
  margin-bottom: 16px;
}

.rule-template-bar {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.manual-hint {
  margin-bottom: 12px;
}

.manual-table-wrap {
  overflow-x: auto;
}

.manual-schedule-table {
  width: 100%;
  min-width: 860px;
  border-collapse: collapse;
  table-layout: auto;
  background: #fff;
}

.manual-schedule-table th,
.manual-schedule-table td {
  border: 1px solid #111827;
  padding: 10px;
  text-align: center;
  vertical-align: middle;
}

.manual-schedule-table th {
  background: #fff;
  color: #111827;
  font-weight: 700;
}

.manual-title {
  font-size: 20px;
  line-height: 1.4;
}

.manual-row-head,
.manual-slot-cell {
  width: 180px;
}

.manual-slot-cell {
  text-align: left;
}

.manual-slot-cell span,
.manual-slot-cell small {
  display: block;
  margin-top: 4px;
  color: #64748b;
}

.manual-cell {
  display: grid;
  gap: 8px;
}

.manual-exact-cell {
  min-width: 120px;
  height: 58px;
}

.manual-fixed-text {
  min-height: 42px;
  white-space: pre-line;
  line-height: 1.55;
}

.manual-person-slot {
  width: 100%;
  min-height: 46px;
  border: 1px dashed #bfdbfe;
  border-radius: 8px;
  background: #eff6ff;
  color: #2563eb;
  cursor: pointer;
  line-height: 1.5;
  padding: 8px;
  text-align: center;
  white-space: pre-line;
}

.exact-empty-slot {
  min-height: 54px;
}

.manual-person-slot.assigned {
  border-style: solid;
  background: #ecfdf5;
  border-color: #86efac;
  color: #047857;
}

.manual-person-slot:hover {
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.16);
}

.manual-person-slot span,
.manual-person-slot small {
  display: block;
}

.manual-empty {
  color: #cbd5e1;
}

.member-input-cell {
  color: #2563eb;
  background: #eff6ff;
  border: 1px dashed #93c5fd;
  border-radius: 6px;
  font-weight: 600;
}

.submit-preview {
  max-width: 220px;
  margin-top: 4px;
  color: #475569;
  white-space: pre-wrap;
  word-break: break-word;
}

.manual-picker-head {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
  margin-bottom: 12px;
}

.manual-selected-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.manual-group-cell {
  width: 80px;
  font-weight: 600;
}

.manual-row-header-cell {
  width: 120px;
  font-weight: 600;
  white-space: pre-line;
}

.ai-alert {
  margin-bottom: 16px;
}

.ai-alert-content {
  align-items: center;
  display: flex;
  gap: 10px;
  justify-content: space-between;
}

@media (max-width: 768px) {
  .toolbar,
  .toolbar-left,
  .toolbar-right,
  .participant-head,
  .candidate-head {
    align-items: stretch;
    flex-direction: column;
  }

  .ai-alert-content {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
