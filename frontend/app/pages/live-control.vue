<script setup lang="ts">
useHead({ title: 'Live Control' })
</script>

<template>
  <div class="flex flex-col gap-6 pt-12">
    <h1 class="titulo text-3xl">
      Live Control
    </h1>
    <AdminGate>
      <LiveControl />
    </AdminGate>
  </div>
</template>
