<script setup lang="ts">
import { computed, ref } from 'vue';

import { FilePenLine } from '@lucide/vue';

import { useWorkspace } from '../shared/workspace';
import FileEditor from './FileEditor.vue';

const props = defineProps<{ name: string }>();
const w = useWorkspace();
const file = computed(() => w.snapshot?.assets?.[props.name]);
const open = ref(false);
</script>
<template>
  <template v-if="file">
    <button class="file-button" :disabled="!file.exists" :title="file.path" @click="open = true">
      <FilePenLine />{{ file.exists ? '编辑' : '缺少'
      }}{{ file.ui.fields.system_prompt ? '系统提示词' : file.ui.title }}
      <small>{{ file.template ? '发行模板' : w.file === 'onboarding' ? '示例文件' : '项目文件' }}</small>
    </button>
    <Teleport to="body"><FileEditor v-if="open" :name="name" :file="file" @close="open = false" /></Teleport>
  </template>
</template>
