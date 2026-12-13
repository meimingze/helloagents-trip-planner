<template>
  <div class="admin-pagination">
    <span aria-live="polite">共 {{ total.toLocaleString('zh-CN') }} 条记录</span>
    <a-pagination
      v-if="total > pageSize"
      size="small"
      :current="page"
      :total="total"
      :page-size="pageSize"
      :show-size-changer="false"
      :show-less-items="true"
      @change="$emit('change', $event)"
    />
  </div>
</template>

<script setup lang="ts">
defineProps<{ page: number; total: number; pageSize: number }>()
defineEmits<{ change: [page: number] }>()
</script>
