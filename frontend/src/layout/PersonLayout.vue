<template>
  <el-container class="person-layout">
    <el-header class="person-header">
      <div class="header-title">
        <el-button class="mobile-menu-button" size="small" @click="menuOpen = true">菜单</el-button>
        <strong>校园工作自动排班与巡检管理系统</strong>
      </div>
      <div class="header-right">
        <span>{{ userStore.user?.real_name || userStore.user?.username }}</span>
        <el-button size="small" @click="passwordDialog?.open()">改密码</el-button>
        <el-button size="small" @click="logout">退出</el-button>
      </div>
    </el-header>
    <el-container class="person-body">
      <div v-if="menuOpen" class="mobile-mask" @click="menuOpen = false" />
      <el-aside width="210px" class="person-aside" :class="{ open: menuOpen }">
        <el-menu router :default-active="$route.path" @select="menuOpen = false">
          <el-menu-item index="/person/home">我的首页</el-menu-item>
          <el-menu-item index="/person/work">我的工作</el-menu-item>
          <el-menu-item index="/person/duty">我的值班</el-menu-item>
          <el-menu-item index="/person/class-schedules">我的课表</el-menu-item>
          <el-menu-item index="/person/inspections">我的巡检</el-menu-item>
        </el-menu>
      </el-aside>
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
.person-layout {
  min-height: 100vh;
}

.person-header {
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

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.person-body {
  min-width: 0;
}

.person-aside {
  background: #fff;
  border-right: 1px solid #e5e7eb;
  transition: transform 0.2s ease;
}

.mobile-menu-button,
.mobile-mask {
  display: none;
}

@media (max-width: 900px) {
  .person-layout,
  .person-body {
    display: block;
  }

  .person-aside {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 1001;
    width: 210px !important;
    transform: translateX(-100%);
    box-shadow: 8px 0 24px rgba(15, 23, 42, 0.12);
  }

  .person-aside.open {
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

  .person-header {
    height: auto;
    min-height: 56px;
    padding: 10px 12px;
    gap: 10px;
  }

  .header-right {
    gap: 6px;
  }

  .header-right span {
    display: none;
  }
}
</style>
