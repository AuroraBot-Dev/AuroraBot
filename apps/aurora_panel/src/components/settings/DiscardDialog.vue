<script setup lang="ts">
import { onMounted, ref } from 'vue';

import { KunButton } from '@kungal/ui-vue';

defineProps<{ message: string }>();
defineEmits<{ cancel: []; discard: [] }>();
const modal = ref<HTMLDialogElement>();
onMounted(() => modal.value?.showModal());
</script>

<template>
  <dialog ref="modal" aria-label="放弃未保存的修改" @cancel.prevent="$emit('cancel')">
    <p>{{ message }}</p>
    <div class="action-row">
      <KunButton variant="light" @click="$emit('cancel')">取消</KunButton>
      <KunButton color="danger" @click="$emit('discard')">放弃修改</KunButton>
    </div>
  </dialog>
</template>

<style scoped>
dialog {
  width: min(350px, 90vw);
  padding: 22px;
  margin: auto;
  color: var(--ink);
  background: var(--paper);
  border-radius: 16px;
}

dialog::backdrop {
  background: #12172b50;
}

.action-row {
  justify-content: flex-end;
  margin-top: 20px;
}
</style>
