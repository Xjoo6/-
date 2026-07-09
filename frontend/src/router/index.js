import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../store/user'
import AdminLayout from '../layout/AdminLayout.vue'
import PersonLayout from '../layout/PersonLayout.vue'

const routes = [
  { path: '/login', component: () => import('../views/Login.vue') },
  {
    path: '/',
    component: AdminLayout,
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', component: () => import('../views/Dashboard.vue'), meta: { title: '首页看板' } },
      { path: 'person-categories', component: () => import('../views/persons/PersonCategory.vue'), meta: { title: '人员类别' } },
      { path: 'persons', component: () => import('../views/persons/PersonList.vue'), meta: { title: '人员信息' } },
      { path: 'groups', component: () => import('../views/persons/GroupList.vue'), meta: { title: '小组管理' } },
      { path: 'locations', component: () => import('../views/locations/LocationList.vue'), meta: { title: '检查地点' } },
      { path: 'class-schedules', component: () => import('../views/schedules/ClassScheduleAdmin.vue'), meta: { title: '课表管理' } },
      { path: 'semester-weeks', component: () => import('../views/schedules/SemesterWeekList.vue'), meta: { title: '周次管理' } },
      { path: 'templates', component: () => import('../views/templates/TemplateList.vue'), meta: { title: '模板管理' } },
      { path: 'schedule-generate', component: () => import('../views/schedules/ScheduleGenerate.vue'), meta: { title: '自动排班' } },
      { path: 'schedule-history', component: () => import('../views/schedules/ScheduleHistory.vue'), meta: { title: '历史排班' } },
      { path: 'inspections', component: () => import('../views/inspections/InspectionTask.vue'), meta: { title: '巡检任务' } },
      { path: 'abnormal-records', component: () => import('../views/inspections/AbnormalRecords.vue'), meta: { title: '异常汇总' } },
      { path: 'ai-settings', component: () => import('../views/system/AiSettings.vue'), meta: { title: 'AI配置' } },
      { path: 'admin-users', component: () => import('../views/system/AdminUserList.vue'), meta: { title: '管理员账号' } },
      { path: 'registration-requests', component: () => import('../views/system/RegistrationRequestList.vue'), meta: { title: '注册申请' } },
      { path: 'sync-logs', component: () => import('../views/logs/LogList.vue'), meta: { title: '同步日志', type: 'sync' } },
      { path: 'operation-logs', component: () => import('../views/logs/LogList.vue'), meta: { title: '操作日志', type: 'operation' } }
    ]
  },
  {
    path: '/person',
    component: PersonLayout,
    redirect: '/person/home',
    children: [
      { path: 'home', component: () => import('../views/personPortal/PersonHome.vue'), meta: { title: '我的首页' } },
      { path: 'tasks', redirect: '/person/work' },
      { path: 'work', component: () => import('../views/personPortal/MyTasks.vue'), props: { taskType: 'work' }, meta: { title: '我的工作' } },
      { path: 'duty', component: () => import('../views/personPortal/MyTasks.vue'), props: { taskType: 'duty' }, meta: { title: '我的值班' } },
      { path: 'class-schedules', component: () => import('../views/personPortal/MyClassSchedules.vue'), meta: { title: '我的课表' } },
      { path: 'inspections', component: () => import('../views/personPortal/MyInspections.vue'), meta: { title: '我的巡检' } }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to) => {
  const store = useUserStore()
  if (to.path !== '/login' && !store.user) return '/login'
  const isPersonPortal = to.path === '/person' || to.path.startsWith('/person/')
  if (store.user?.role === 'person') {
    if (to.path === '/' || (!isPersonPortal && to.path !== '/login')) return '/person/home'
  }
  if (store.user?.role === 'admin' && isPersonPortal) return '/dashboard'
})

export default router
