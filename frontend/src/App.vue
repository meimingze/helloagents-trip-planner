<template>
  <div class="app-shell">
    <header class="site-header">
      <router-link to="/" class="site-brand"><CompassOutlined /> 智能旅行助手</router-link>
    </header>
    <main><router-view /></main>
    <footer class="site-footer">Powered by HelloAgents</footer>
  </div>
</template>

<script setup lang="ts">
import { CompassOutlined } from '@ant-design/icons-vue'
</script>

<style>
#app {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif;
}
.app-shell { min-height: 100vh; background: #f8f6f1; }
.site-header {
  width: min(1200px, calc(100% - 48px));
  margin: 0 auto;
  min-height: 62px;
  display: flex;
  align-items: center;
}
.site-brand { display: inline-flex; align-items: center; gap: 8px; color: #232d27; font-size: 17px; font-weight: 700; }
.site-brand .anticon { color: #a5442b; font-size: 21px; }
.site-footer { padding: 18px; text-align: center; color: #59625c; font-size: 13px; }
@media (max-width: 760px) {
  .site-header { width: calc(100% - 36px); min-height: 56px; }
}
</style>
