<script setup lang="ts">
import type { Field } from './toml';

import { KunInput, KunNumberInput, KunSwitch, KunTextarea } from '@kungal/ui-vue';

import { fieldError } from './toml';
defineProps<{ fields: Field[]; review: boolean }>();
function display(value: Field['value']) {
  if (typeof value === 'boolean') return value ? '开启' : '关闭';
  return value === '' ? '（空）' : String(value);
}
</script>
<template>
  <template v-for="field in fields" :key="field.start">
    <div v-if="review" class="change">
      <b>{{ field.label }}</b>
      <div>
        <del>{{ display(field.original) }}</del>
        <strong>{{ display(field.value) }}</strong>
      </div>
    </div>
    <div v-else class="preference-row config-field" :class="{ multiline: field.widget === 'textarea' }">
      <span class="min-w-0 flex-1 wrap-anywhere">
        {{ field.label }}
        <small>{{ field.key }}</small>
        <small v-if="field.description">{{ field.description }}</small>
        <small v-if="field.widget === 'credential'">只填写环境变量名，请勿输入密钥。</small>
      </span>
      <KunSwitch v-if="typeof field.value === 'boolean'" :aria-label="field.label" size="sm" v-model="field.value" />
      <div class="setting-number" v-else-if="typeof field.value === 'number' || field.value === null">
        <KunNumberInput v-model="field.value" size="sm" :aria-label="field.label" :step="field.float ? 0.1 : 1" />
      </div>
      <KunTextarea
        v-else-if="field.widget === 'textarea'"
        v-model="field.value"
        :aria-label="field.label"
        resize="vertical"
        :rows="6"
      />
      <div v-else class="setting-input">
        <KunInput
          :model-value="field.value"
          @update:model-value="field.value = String($event)"
          size="sm"
          :aria-label="field.label"
          v-bind="{ autocomplete: 'off' }"
        />
      </div>
    </div>
    <span v-if="fieldError(field)" class="form-error">{{ fieldError(field) }}</span>
  </template>
</template>

<style scoped>
.config-field {
  min-height: 58px;
  padding: 11px 0;
}

.setting-input {
  width: min(47%, 245px);
}

.setting-number {
  width: 165px;
}

.config-field.multiline {
  flex-direction: column;
  gap: 12px;
  align-items: stretch;
}

.change {
  padding: 18px 0;
}

.change b {
  font-weight: 500;
}

.change > div {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
  padding-top: 7px;
  font: var(--type-secondary)/1.6 var(--mono);
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.change del {
  color: var(--muted);
}

.change strong {
  font-weight: 500;
  color: var(--accent);
}

.is-narrow .config-field:has(.setting-input, .setting-number) {
  flex-direction: column;
  gap: 10px;
  align-items: stretch;
}

.is-narrow .setting-input,
.is-narrow .setting-number {
  width: 100%;
}

.change + .change {
  border-top: 1px solid var(--border);
}
</style>
