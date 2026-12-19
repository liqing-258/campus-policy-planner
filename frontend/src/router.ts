import { createRouter, createWebHistory } from 'vue-router'
import { getToken } from './api/client'
import WelcomeView from './views/WelcomeView.vue'
import LoginView from './views/LoginView.vue'
import DashboardView from './views/DashboardView.vue'
import LibraryView from './views/LibraryView.vue'
import AskView from './views/AskView.vue'
import GuideView from './views/GuideView.vue'
import GuideDetailView from './views/GuideDetailView.vue'
import MatchView from './views/MatchView.vue'
import PlansView from './views/PlansView.vue'
import CalendarView from './views/CalendarView.vue'
import FavoritesView from './views/FavoritesView.vue'
import RulesView from './views/RulesView.vue'
import AdminView from './views/AdminView.vue'
import AdminManageView from './views/AdminManageView.vue'
import AccountView from './views/AccountView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    // meta.title 由 App.vue 顶栏读取，页面里不再各写一份标题
    { path: '/welcome', name: 'welcome', component: WelcomeView, meta: { public: true, title: '知校' } },
    /**
     * `/login` 继续保留，与 `/welcome` 同一个落地页。
     *
     * 不能删：旧书签、`start-backend.bat`、答辩脚本、CDP 验收都写着 `/login`；
     * 删掉之后它们会掉进未匹配路由，被守卫弹回落地页，看起来像"登录入口没了"。
     *
     * **R23 起默认不再自动开窗**（用户要先看见首屏）：`?open=1` 才直接拉开登录小窗，
     * `?redirect=` 让落地页知道登完去哪——两个参数都在 WelcomeView 里读。
     */
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { public: true, title: '登录' },
    },
    { path: '/', name: 'dashboard', component: DashboardView, meta: { title: '工作台' } },
    { path: '/library', name: 'library', component: LibraryView, meta: { title: '政策知识库' } },
    // 指南是 R12 新增的"先浏览、再办事"入口：正文实时取自知识库，不是另建的库
    { path: '/guides', name: 'guides', component: GuideView, meta: { title: '校园事务指南' } },
    {
      path: '/guides/:key',
      name: 'guide-detail',
      component: GuideDetailView,
      meta: { title: '事项详情' },
    },
    { path: '/ask', name: 'ask', component: AskView, meta: { title: '智能问答' } },
    { path: '/match', name: 'match', component: MatchView, meta: { title: '资格匹配', studentOnly: true } },
    { path: '/plans', name: 'plans', component: PlansView, meta: { title: '计划与任务', studentOnly: true } },
    // 校园日历（R14）：读的是 tasks 表本身，个人日程在 calendar_events
    { path: '/calendar', name: 'calendar', component: CalendarView, meta: { title: '校园日历' } },
    // 常用政策收藏（R17）：一张 user+target 关联表，四类目标实时 JOIN 展示
    { path: '/favorites', name: 'favorites', component: FavoritesView, meta: { title: '我的收藏' } },
    { path: '/account', name: 'account', component: AccountView, meta: { title: '个人资料与设置' } },
    // 数据中心是 R9 新增的管理员专属页：后端两条接口都挂了 @admin_required
    { path: '/admin', name: 'admin', component: AdminView, meta: { adminOnly: true, title: '数据中心' } },
    { path: '/rules', name: 'rules', component: RulesView, meta: { adminOnly: true, title: '规则管理' } },
    { path: '/admin/manage', name: 'admin-manage', component: AdminManageView, meta: { adminOnly: true, title: '用户与内容管理' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  if (to.meta.public) return true
  if (!getToken()) return { name: 'welcome', query: { redirect: to.fullPath } }
  if (to.meta.adminOnly) {
    // 角色判断只做体验层拦截，真正的权限由后端 @admin_required 决定。
    // 前端隐藏入口不等于安全——这点在接口清单 §7 里写清了。
    const raw = localStorage.getItem('zxx_user')
    try {
      const user = raw ? JSON.parse(raw) : null
      if (user && user.role !== 'admin') return { name: 'dashboard' }
    } catch {
      /* 解析失败就放行，交给后端 403 */
    }
  }
  if (to.meta.studentOnly) {
    // 管理员不做学生画像、资格匹配、计划与任务；入口隐藏之外，手输URL也回工作台。
    try {
      const raw = localStorage.getItem('zxx_user')
      const user = raw ? JSON.parse(raw) : null
      if (user && user.role === 'admin') return { name: 'dashboard' }
    } catch {
      /* 解析失败就放行，交给后端 */
    }
  }
  return true
})

export default router
