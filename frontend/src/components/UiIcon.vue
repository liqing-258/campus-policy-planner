<script setup lang="ts">
/**
 * 功能图标（R27）。
 *
 * 替换侧栏与工作台快捷入口原先混用的 Unicode 几何符号（▤ ◎ ▦ ▩ …）：
 * 这些字符在不同字体里大小、基线、粗细不一，缩到 16px 时有的发黑、有的发虚，
 * 而且“问号/同心圆”本身也表达不清功能。这一套统一为 24×24 线性图标，
 * `currentColor` 描边；图形语义与各功能一一对应，并保留 1.75 的轻量笔触。
 *
 * 名称与 App.vue / DashboardView.vue 的 `icon` 字段一致；未知名称显示一颗
 * 小星，至少不会破图。
 */
withDefaults(
  defineProps<{
    name: string
    size?: number
  }>(),
  { size: 18 },
)
</script>

<template>
  <svg
    class="ui-icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.75"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <!-- 工作台：错落的四格看板 -->
    <template v-if="name === 'dashboard'">
      <rect x="3.5" y="3.5" width="7.2" height="7.2" rx="2" />
      <rect x="13.8" y="3.5" width="6.7" height="4.8" rx="1.8" />
      <rect x="3.5" y="14" width="7.2" height="6.5" rx="2" />
      <rect x="13.8" y="11.5" width="6.7" height="9" rx="2" />
    </template>

    <!-- 校园事务指南：指南针，先辨方向 -->
    <template v-else-if="name === 'guide'">
      <circle cx="12" cy="12" r="8.5" />
      <path d="m15.7 8.3-2.1 5.3-5.3 2.1 2.1-5.3 5.3-2.1Z" />
      <circle cx="12" cy="12" r="0.85" fill="currentColor" stroke="none" />
    </template>

    <!-- 智能问答：带三个等待点的对话气泡 -->
    <template v-else-if="name === 'ask'">
      <path d="M7.7 19.7A8.6 8.6 0 1 0 4.1 16L2.8 21.4l4.9-1.7Z" />
      <path d="M7.8 11.6h.01M12 11.6h.01M16.2 11.6h.01" stroke-width="2.5" />
    </template>

    <!-- 资格匹配：盾牌里的复核勾 -->
    <template v-else-if="name === 'match'">
      <path d="M12 3.2 5 6.1v5.2c0 4.4 2.7 7.8 7 9.9 4.3-2.1 7-5.5 7-9.9V6.1l-7-2.9Z" />
      <path d="m8.4 11.6 2.4 2.4 4.8-4.8" />
    </template>

    <!-- 计划与任务：夹板 + 完成勾 -->
    <template v-else-if="name === 'plans'">
      <rect x="5" y="4.5" width="14" height="16" rx="2.6" />
      <rect x="9" y="2.6" width="6" height="3.2" rx="1.3" />
      <path d="m8.6 12.8 2.2 2.2 4.7-4.8M8.6 17.4h6.8" />
    </template>

    <!-- 校园日历：日期格 -->
    <template v-else-if="name === 'calendar'">
      <rect x="3.5" y="5" width="17" height="15.5" rx="3" />
      <path d="M7.5 3v4M16.5 3v4M3.5 10h17" />
      <path d="M8 14h2M14 14h2M8 17h3" />
    </template>

    <!-- 政策知识库：三册并列 + 一册斜放 -->
    <template v-else-if="name === 'library'">
      <rect x="4.3" y="4.2" width="3.4" height="15.6" rx="1" />
      <rect x="9.5" y="4.2" width="3.4" height="15.6" rx="1" />
      <path d="m15.3 5.2 2.8-.7 3.3 14.5-2.8.6z" />
    </template>

    <!-- 我的收藏：五角星 -->
    <template v-else-if="name === 'star'">
      <path d="m12 3.4 2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 17.3l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9L12 3.4Z" />
    </template>

    <!-- 个人资料：头像 -->
    <template v-else-if="name === 'user'">
      <circle cx="12" cy="8.2" r="3.6" />
      <path d="M4.5 20c.7-3.6 3.6-5.5 7.5-5.5s6.8 1.9 7.5 5.5" />
    </template>

    <!-- 数据中心：三根柱状条 -->
    <template v-else-if="name === 'chart'">
      <path d="M4.5 20v-6.2M12 20V4.5M19.5 20V9.2" stroke-width="2.2" />
      <path d="M3 20h18" />
    </template>

    <!-- 用户与内容：双人头像 -->
    <template v-else-if="name === 'users'">
      <circle cx="9" cy="8" r="3.2" />
      <path d="M3 19c.3-3 2.5-4.8 6-4.8s5.7 1.8 6 4.8" />
      <path d="M15.6 5.3a3.2 3.2 0 0 1 0 6.2M17.1 14.4c2.1.5 3.5 1.9 3.9 4.1" />
    </template>

    <!-- 规则管理：调节滑杆 -->
    <template v-else-if="name === 'rules'">
      <path d="M4 7h8.2M17.8 7H20M4 17h2.2M11.8 17H20" />
      <circle cx="15" cy="7" r="2.2" />
      <circle cx="9" cy="17" r="2.2" />
    </template>

    <!-- 兜底：一颗小星 -->
    <template v-else>
      <path d="m12 3.5 2.4 5 5.5.8-4 3.9.9 5.5-4.8-2.6-4.8 2.6.9-5.5-4-3.9 5.5-.8 2.4-5Z" />
    </template>
  </svg>
</template>

<style scoped>
.ui-icon {
  display: block;
  flex: none;
}
</style>
