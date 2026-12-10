<script setup lang="ts">
// Montado só dentro do AdminGate, então a busca nunca roda sem sessão.
const { adminFetch } = useAdminSession()
const edicoes = ref<{ id: number, ano: number }[]>([])
onMounted(async () => {
  edicoes.value = await adminFetch('/admin/edicoes')
})
</script>

<template>
  <ul v-if="edicoes.length" class="list-disc pl-6">
    <li v-for="e in edicoes" :key="e.id">Edição {{ e.ano }}</li>
  </ul>
  <p v-else class="text-muted">Nenhuma edição cadastrada.</p>
</template>
