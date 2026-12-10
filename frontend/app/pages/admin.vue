<script setup lang="ts">
useHead({ title: 'Admin' })
</script>

<template>
  <div class="flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Admin</h1>
    <AdminGate>
      <AdminEdicoes />
    </AdminGate>
  </div>
</template>
