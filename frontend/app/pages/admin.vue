<script setup lang="ts">
useHead({ title: 'Admin' })
</script>

<template>
  <div class="pt-12">
    <p class="text-sm text-muted">
      pySandu Awards
    </p>
    <h1 class="titulo mt-1 text-4xl">
      Preparar a edição
    </h1>
    <AdminGate class="mt-10">
      <AdminPainel />
    </AdminGate>
  </div>
</template>
