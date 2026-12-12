import type { AST } from 'toml-eslint-parser';

import type { SettingsFile } from './catalog';

import { parseTOML } from 'toml-eslint-parser';

type Scalar = boolean | number | string;
export interface Field {
  label: string;
  key: string;
  start: number;
  end: number;
  original: Scalar;
  value: null | Scalar;
  float: boolean;
}

/** 仅映射已有的标量节点，不展开数组、内联表或未知插件。 */
export function editableFields(file: SettingsFile, content: string): Field[] {
  if (Object.keys(file.labels).length === 0) return [];
  const fields: Field[] = [];
  const profiles = file.id === 'org.aurora.model:configs/profiles';
  function collect(pair: AST.TOMLKeyValue, table: (number | string)[]) {
    const value = pair.value;
    if (value.type !== 'TOMLValue' || value.value instanceof Date) return;
    if (
      typeof value.value === 'number' &&
      (!Number.isFinite(value.value) || (value.kind === 'integer' && !Number.isSafeInteger(value.value)))
    )
      return;
    const path = [...table, ...pair.key.keys.map((key) => (key.type === 'TOMLBare' ? key.name : key.value))];
    const profile = profiles ? path.shift() : undefined;
    if (profiles && typeof profile !== 'string') return;
    if (path.some((key) => typeof key !== 'string' || key.includes('.'))) return;
    const key = path.join('.');
    if (!Object.hasOwn(file.labels, key)) return;
    const label = file.labels[key];
    if (!label) return;
    fields.push({
      key,
      label: profile ? `${profile} · ${label}` : label,
      start: value.range[0],
      end: value.range[1],
      original: value.value,
      value: value.value,
      float: value.kind === 'float',
    });
  }
  for (const entry of parseTOML(content).body[0].body) {
    if (entry.type === 'TOMLKeyValue') collect(entry, []);
    else if (entry.kind === 'standard') for (const pair of entry.body) collect(pair, entry.resolvedKey);
  }
  return fields;
}

export function fieldError(field: Field) {
  const value = field.value;
  if (value === null) return '请填写数值。';
  if (field.key === 'credential' && !/^[A-Za-z_][A-Za-z0-9_]*$/.test(String(value)))
    return '只填写环境变量名，请勿输入密钥。';
  if (typeof value === 'number' && (!Number.isFinite(value) || (!field.float && !Number.isSafeInteger(value))))
    return '请检查数值范围和精度。';
  return '';
}

/** 使用原文偏移量逐段拼接，保留注释、换行和未识别的字段。 */
export function patchToml(content: string, changes: Field[]) {
  let output = '';
  let offset = 0;
  for (const field of changes) {
    const value = field.value;
    if (fieldError(field)) throw new Error('配置值无效');
    let literal = JSON.stringify(value).replaceAll('\u007F', String.raw`\u007f`);
    if (field.float && /^-?\d+$/.test(literal)) literal += '.0';
    output += content.slice(offset, field.start) + literal;
    offset = field.end;
  }
  return output + content.slice(offset);
}
