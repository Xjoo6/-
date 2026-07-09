<template>
  <el-container class="layout">
    <div v-if="menuOpen" class="mobile-mask" @click="menuOpen = false" />
    <el-aside width="230px" class="aside" :class="{ open: menuOpen }">
      <div class="brand">校园排班巡检系统</div>
      <el-menu router :default-active="$route.path" background-color="#ffffff" @select="menuOpen = false">
        <el-menu-item index="/dashboard">首页看板</el-menu-item>
        <el-sub-menu index="people">
          <template #title>人员管理</template>
          <el-menu-item index="/person-categories">人员类别</el-menu-item>
          <el-menu-item index="/persons">人员信息</el-menu-item>
          <el-menu-item index="/groups">小组管理</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/locations">检查地点</el-menu-item>
        <el-menu-item index="/class-schedules">课表管理</el-menu-item>
        <el-menu-item index="/semester-weeks">周次管理</el-menu-item>
        <el-menu-item index="/templates">模板管理</el-menu-item>
        <el-menu-item index="/schedule-generate">自动排班</el-menu-item>
        <el-menu-item index="/schedule-history">历史排班</el-menu-item>
        <el-menu-item index="/inspections">巡检任务</el-menu-item>
        <el-menu-item index="/abnormal-records">异常汇总</el-menu-item>
        <el-sub-menu index="system">
          <template #title>系统管理</template>
          <el-menu-item index="/ai-settings">AI配置</el-menu-item>
          <el-menu-item index="/admin-users">管理员账号</el-menu-item>
          <el-menu-item index="/registration-requests">注册申请</el-menu-item>
          <el-menu-item index="/sync-logs">同步日志</el-menu-item>
          <el-menu-item index="/operation-logs">操作日志</el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-aside>
    <el-container class="main-container">
      <el-header class="header">
        <div class="header-title">
          <el-button class="mobile-menu-button" size="small" @click="menuOpen = true">菜单</el-button>
          <strong>{{ $route.meta.title || '后台管理' }}</strong>
        </div>
        <div class="user-box">
          <span>{{ userStore.user?.real_name || userStore.user?.username }}</span>
          <el-button size="small" @click="passwordDialog?.open()">改密码</el-button>
          <el-button size="small" @click="logout">退出</el-button>
        </div>
      </el-header>
      <el-main>
        <router-view />
      </el-main>
    </el-container>
    <ChangePasswordDialog ref="passwordDialog" />
  </el-container>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import ChangePasswordDialog from '../components/ChangePasswordDialog.vue'
import { useUserStore } from '../store/user'

const router = useRouter()
const userStore = useUserStore()
const passwordDialog = ref(null)
const menuOpen = ref(false)

function logout() {
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout {
  min-height: 100vh;
}

.aside {
  background: #fff;
  border-right: 1px solid #e5e7eb;
  transition: transform 0.2s ease;
}

.brand {
  height: 58px;
  display: flex;
  align-items: center;
  padding: 0 18px;
  font-weight: 700;
  border-bottom: 1px solid #e5e7eb;
}

.main-container {
  min-width: 0;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  border-bottom: 1px solid #e5e7eb;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.header-title strong {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-box {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-shrink: 0;
}

.mobile-menu-button,
.mobile-mask {
  display: none;
}

@media (max-width: 900px) {
  .layout {
    display: block;
  }

  .aside {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 1001;
    width: 230px !important;
    transform: translateX(-100%);
    box-shadow: 8px 0 24px rgba(15, 23, 42, 0.12);
  }

  .aside.open {
    transform: translateX(0);
  }

  .mobile-mask {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 1000;
    background: rgba(15, 23, 42, 0.35);
  }

  .mobile-menu-button {
    display: inline-flex;
  }

  .header {
    height: auto;
    min-height: 56px;
    padding: 10px 12px;
    gap: 10px;
  }

  .user-box {
    gap: 6px;
  }

  .user-box span {
    display: none;
  }
}
</style>
