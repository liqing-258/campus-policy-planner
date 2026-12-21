<script setup lang="ts">
/**
 * 应用外壳：顶栏 + 左侧导航 + 内容区。
 *
 * 布局参照已部署的「智能教室设备管控系统」（120.27.211.217）：
 * 同一套顶栏高度、同一组深色面板令牌、同样的"当前范围 + 用户块 + 退出"右侧结构，
 * 目的是让两个课程项目看起来出自同一个产品线，而不是两套各自为政的作业。
 *
 * 这里**不出现任何建设进度信息**（里程碑、接口条数、测试项数、阶段说明）。
 * 那些属于仓库文档与答辩材料；产品界面上只该有用户用得着的东西。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, setUnauthorizedHandler, type Health } from './api/client'
import { useAuthStore } from './stores/auth'
import { useQAStore } from './stores/qa'
import BubbleFx from './components/BubbleFx.vue'
import LogoMark from './components/LogoMark.vue'
import UiIcon from './components/UiIcon.vue'

const auth = useAuthStore()
const qa = useQAStore()
const router = useRouter()
const route = useRoute()
const health = ref<Health | null>(null)
const healthError = ref('')
/** R25：≤900px 的导航默认折叠为“菜单”，避免12个入口铺成三行挤走内容。 */
const mobileNavOpen = ref(false)
watch(() => route.fullPath, () => { mobileNavOpen.value = false })

onMounted(async () => {
  // 3001（令牌失效）由 API 层统一回调过来。这里**必须走完整的登出**而不是只跳登录页：
  // 问答缓存落在 sessionStorage 里，不随令牌失效，只跳页的话下一个人登录后
  // 一进问答页就能看到上一个人的提问与解答。隐私问题的修法就是"登出即清缓存"。
  setUnauthorizedHandler(() => {
    auth.logout()
    router.push({ name: 'login' })
  })
  await auth.restore()
  try {
    health.value = await api.get<Health>('/health')
  } catch (err) {
    healthError.value = err instanceof Error ? err.message : '服务连接失败'
  }
})

/**
 * 退出登录必须**同时清掉问答缓存**。
 *
 * 会话缓存放在 sessionStorage 里，登录态一换它不会自动失效——下一个在这台机器上
 * 登录的人（比如机房里换人用）一进问答页就会看到上一个人的提问与解答。
 * 这是隐私问题，不是体验问题。
 */
function logout() {
  qa.clear()
  auth.logout()
  router.push({ name: 'login' })
}

const pageTitle = computed(() => (route.meta.title as string) || '')

/**
 * 降级横幅的第二行：缺什么变量 + 找过哪些 .env。
 *
 * 存在的意义是让"我明明配过密钥"这种疑问在界面上就能自证：如果列表里
 * 项目根的 .env 标着"不存在"，那就是 exe 被放在别的目录、路径没对上；
 * 如果标着"已读到"却仍降级，那才是变量名写错或值为空。
 * 只用后端给的 set/missing，**前端拿不到也不显示密钥值**。
 */
const degradedHint = computed(() => {
  const cfg = health.value?.llm_config
  if (!cfg) return ''
  const parts: string[] = []
  if (cfg.missing?.length) parts.push(`缺 ${cfg.missing.join('、')}`)
  const files = cfg.env_files ?? []
  if (files.length) {
    const seen = files.map((f) => `${f.path}${f.found ? '（已读到）' : '（不存在）'}`).join('；')
    parts.push(`已查找 ${seen}`)
  }
  return parts.join('；')
})

/** 登录页不套外壳：套了会出现"顶栏 + 整页登录卡"两层，品牌写两遍 */
const isPublic = computed(() => Boolean(route.meta.public))

/**
 * 导航按角色过滤。分组是为了让"办事"和"查资料 / 管配置"分开——
 * 学生每天只用到前两组，管理员才需要第三组。
 *
 * 隐藏入口不是权限控制：`/rules` 与所有写接口后端都有 @admin_required，
 * 手工输地址也会被接口层拒绝（接口清单 §7）。
 */
const navGroups = computed(() => {
  const groups = [
    {
      title: '事务办理',
      items: [
        { to: '/', label: '工作台', icon: 'dashboard' },
        // 指南排在问答之前：先能自己看懂"该办什么、带什么"，
        // 再决定要不要问 AI，顺序与学生的实际路径一致
        { to: '/guides', label: '校园事务指南', icon: 'guide' },
        { to: '/ask', label: '智能问答', icon: 'ask' },
        { to: '/match', label: '资格匹配', icon: 'match' },
        { to: '/plans', label: '计划与任务', icon: 'plans' },
        // 日历排在计划之后：先看"要做什么"，再看"排在哪天"
        { to: '/calendar', label: '校园日历', icon: 'calendar' },
      ],
    },
    {
      title: '政策资料',
      items: [
        { to: '/library', label: '政策知识库', icon: 'library' },
        // 收藏是个人常用信息库，与知识库并列：一个看「全部政策」，一个看「我常用的」
        { to: '/favorites', label: '我的收藏', icon: 'star' },
        { to: '/account', label: '个人资料', icon: 'user' },
      ],
    },
  ]
  if (auth.isAdmin) {
    groups.push({
      title: '系统管理',
      items: [
        // 数据中心排在规则管理之前：它是管理员每天都在看的，规则管理是偶尔改一次
        { to: '/admin', label: '数据中心', icon: 'chart' },
        { to: '/admin/manage', label: '用户与内容', icon: 'users' },
        { to: '/rules', label: '规则管理', icon: 'rules' },
      ],
    })
    // R26：管理员不做学生画像、资格匹配、计划与任务；从导航移除这两个学生入口。
    groups[0].items = groups[0].items.filter((item) => item.to !== '/match' && item.to !== '/plans')
  }
  return groups
})

const roleLabel = computed(() => {
  const map: Record<string, string> = { admin: '管理员', student: '学生' }
  return map[auth.user?.role ?? ''] ?? auth.user?.role ?? '未登录'
})

const initials = computed(() => (auth.displayName || '?').slice(0, 1).toUpperCase())
</script>

<template>
  <!-- 气泡光标与点击破裂：挂在最外层，公共页与内页都有。
       组件内部自己判断 reduced-motion 与触屏，不启用时它连 canvas 都不创建 -->
  <BubbleFx />

  <!-- 公共路由（落地页 / 登录页）独立成页，不套应用外壳 -->
  <router-view v-if="isPublic" />

  <div v-else class="app">
    <a class="skip-link" href="#main-content">跳到主要内容</a>
    <!-- 降级提示条：常驻不可关闭。未配模型时只说清"会发生什么"，不假装是故障 -->
    <div v-if="health && health.llm_mode === 'degraded'" class="degraded">
      <strong>降级模式</strong>
      <span>未配置模型密钥：问答只返回检索到的政策原文，不做归纳总结。其余功能不受影响。</span>
      <!-- 光说"未配置"等于把定位工作丢给用户：配过 key 的人只会觉得系统有 bug。
           这里把"缺哪个变量、找过哪些 .env"直接摆出来，一眼能看出是不是路径问题。 -->
      <span v-if="degradedHint" class="degraded-hint">{{ degradedHint }}</span>
    </div>

    <header class="topbar">
      <div class="brand">
        <LogoMark :size="36" />
        <div class="brand-text">
          <strong>知校</strong>
          <small>校园政策理解与事务规划</small>
        </div>
      </div>

      <button
        v-if="auth.isLoggedIn && !healthError"
        class="btn btn-sm btn-ghost nav-toggle"
        type="button"
        aria-controls="app-nav"
        :aria-expanded="mobileNavOpen"
        @click="mobileNavOpen = !mobileNavOpen"
      ><span aria-hidden="true">☰</span> {{ mobileNavOpen ? '收起菜单' : '菜单' }}</button>

      <span class="divider" />

      <div class="page-title">{{ pageTitle }}</div>

      <div class="spacer" />

      <div v-if="auth.isLoggedIn" class="scope-label" :title="auth.isAdmin ? '管理员可按职责查看必要的数据并执行管理操作，变更均留痕' : '所有个人数据按当前账号隔离'">
        {{ auth.isAdmin ? '管理范围 · 按职责' : '个人数据 · 仅本人' }}
      </div>

      <div v-if="auth.isLoggedIn" class="who">
        <span class="avatar">{{ initials }}</span>
        <div class="who-text">
          <strong>{{ auth.displayName }}</strong>
          <small>{{ roleLabel }}</small>
        </div>
      </div>

      <button v-if="auth.isLoggedIn" class="btn btn-sm btn-ghost" @click="logout">退出</button>
    </header>

    <div class="main">
      <aside
        v-if="auth.isLoggedIn && !healthError"
        id="app-nav"
        :class="['side', { open: mobileNavOpen }]"
      >
        <nav aria-label="主导航">
          <template v-for="group in navGroups" :key="group.title">
            <div class="nav-title">{{ group.title }}</div>
            <router-link
              v-for="item in group.items"
              :key="item.to"
              :to="item.to"
              class="nav-item"
              active-class="on"
              :exact-active-class="item.to === '/' ? 'on' : ''"
              @click="mobileNavOpen = false"
            >
              <span class="nav-icon"><UiIcon :name="item.icon" :size="18" /></span>
              <span>{{ item.label }}</span>
            </router-link>
          </template>
        </nav>

        <div class="side-foot">
          <div v-if="health" class="side-meta">
            <span class="dot" :class="health.db === 'ok' ? 'ok' : 'bad'" />
            服务正常 · 政策 {{ health.document_count }} 份
          </div>
          <div v-else-if="healthError" class="side-meta">
            <span class="dot bad" />
            服务未连接
          </div>
        </div>
      </aside>

      <section id="main-content" class="content" tabindex="-1">
        <div v-if="healthError" class="card">
          <h3>无法连接服务</h3>
          <p class="muted small">{{ healthError }}</p>
          <p class="muted tiny mono">请确认后端已启动（默认 http://127.0.0.1:5000）</p>
        </div>
        <!--
          切换过渡。三处选择都是刻意的：

          1. **用 `mode="out-in"`**：不设时新旧两页会同时存在、一上一下叠着淡，
             中途能看到两段标题并排（尤其两页都从顶部开始时）。out-in 让旧页先退、
             新页再进，代价是总时长翻倍，所以单程压到 150/210ms。
          2. **位移用 6px 而不是 30px**：内容区里长页面很多，位移太大会让人以为
             "页面滚动了"。轻微上浮只表达"换了一页"，不干扰阅读位置。
          3. **只在 `content` 里做，不包 `main`**：侧栏与顶栏是常驻外壳，
             包进去会让导航条每切一次都闪一下。
        -->
        <router-view v-else v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" :key="route.path" />
          </Transition>
        </router-view>
      </section>
    </div>
  </div>
</template>

<style scoped>
.app {
  min-height: 100%;
  display: flex;
  flex-direction: column;
}

.skip-link {
  position: absolute;
  left: 12px;
  top: -60px;
  z-index: 100;
  padding: 8px 12px;
  border-radius: 6px;
  background: var(--c-primary);
  color: #fff;
  font-size: 13px;
}

.skip-link:focus {
  top: 8px;
}

.degraded {
  display: flex;
  gap: var(--space-2);
  padding: 7px var(--space-6);
  background: var(--c-warn-bg);
  border-bottom: 1px solid var(--c-warn-border);
  color: var(--c-unknown);
  font-size: 12.5px;
}

.degraded-hint {
  opacity: 0.78;
  font-size: 11.5px;
  user-select: text;
}

.topbar {
  height: 56px;
  flex: none;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 0 var(--space-4);
  background: var(--c-surface);
  border-bottom: 1px solid var(--c-border);
  position: sticky;
  top: 0;
  z-index: 30;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}

.brand-text strong {
  font-size: 16px;
}

.brand-text small {
  font-size: 12px;
  color: var(--c-text-2);
}

.nav-toggle {
  display: none;
  white-space: nowrap;
}

.divider {
  width: 1px;
  height: 20px;
  background: var(--c-border-strong);
}

.page-title {
  font-size: 14.5px;
  color: var(--c-text-2);
}

.spacer {
  flex: 1;
}

.scope-label {
  font-size: 11.5px;
  color: var(--c-text-2);
  padding: 4px 9px;
  border-radius: 7px;
  background: var(--c-surface-2);
  border: 1px solid var(--c-border);
  white-space: nowrap;
}

.who {
  display: flex;
  align-items: center;
  gap: 8px;
}

.avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--c-primary-weak);
  border: 1px solid var(--c-primary-border);
  color: var(--c-primary);
  font-size: 12.5px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
}

.who-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}

.who-text strong {
  font-size: 12.5px;
  font-weight: 600;
}

.who-text small {
  font-size: 11px;
  color: var(--c-text-2);
}

.main {
  flex: 1;
  display: flex;
  align-items: stretch;
  min-height: 0;
}

.side {
  width: 196px;
  flex: none;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3) 10px;
  background: var(--c-surface);
  border-right: 1px solid var(--c-border);
  position: sticky;
  top: 56px;
  align-self: flex-start;
  height: calc(100vh - 56px);
}

nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.nav-title {
  font-size: 12.5px;
  letter-spacing: 0.6px;
  color: var(--c-dim);
  padding: 12px 10px 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-control);
  color: var(--c-text);
  font-size: 15px;
  line-height: 1.45;
  border: 1px solid transparent;
}

.nav-item:hover {
  background: var(--c-surface-2);
}

.nav-item.on {
  /* 浅底上不再用"深色渐变铺满"：那样整块比周围暗一大截，像被按下去。
     改为浅色主色调底 + 左侧 2px 实线，颜色深浅不再是唯一信号 */
  background: var(--c-primary-weak);
  border-color: var(--c-primary-border);
  color: var(--c-primary);
  font-weight: 600;
  box-shadow: inset 2px 0 0 var(--c-primary);
}

.nav-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  flex: none;
  opacity: 0.85;
}

.side-foot {
  margin-top: auto;
  padding: var(--space-2) 10px;
  border-top: 1px solid var(--c-border);
}

.side-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--c-text-2);
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--c-dim);
  flex: none;
}

.dot.ok {
  background: var(--c-met);
}

.dot.bad {
  background: var(--c-not-met);
}

.content {
  flex: 1;
  min-width: 0;
  padding: var(--space-4) var(--space-6) var(--space-8);
  overflow-x: hidden;
}

/* ---------- 页面切换过渡 ---------- */
.page-enter-active {
  transition: opacity 0.21s ease, transform 0.21s cubic-bezier(0.22, 0.9, 0.25, 1);
}

.page-leave-active {
  transition: opacity 0.15s ease, transform 0.15s ease;
}

.page-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.page-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* 动效偏好为"减少"时不做位移动画，只保留极短淡入淡出，
   避免 out-in 期间出现"空白一瞬" */
@media (prefers-reduced-motion: reduce) {
  .page-enter-active,
  .page-leave-active {
    transition: opacity 0.12s ease;
  }
  .page-enter-from,
  .page-leave-to {
    transform: none;
  }
}

@media (max-width: 900px) {
  .main {
    flex-direction: column;
  }
  .nav-toggle {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    min-height: 34px;
  }
  .side {
    display: none;
    width: 100%;
    height: auto;
    position: static;
    border-right: none;
    border-bottom: 1px solid var(--c-border);
    padding: var(--space-2) var(--space-3);
  }
  .side.open {
    display: flex;
  }
  .side nav {
    display: flex;
    flex-direction: column;
    flex-wrap: nowrap;
    gap: 2px;
  }
  .side .nav-title {
    padding-top: 8px;
  }
  .side .side-foot {
    margin-top: var(--space-2);
  }
  .brand-text small,
  .scope-label,
  .page-title,
  .who-text {
    display: none;
  }
  .topbar {
    gap: var(--space-2);
    padding: 0 var(--space-3);
  }
  .content {
    padding: var(--space-3);
  }
}
</style>
