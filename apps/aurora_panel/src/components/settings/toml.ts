import type { AST } from 'toml-eslint-parser';

import type { SettingsFile } from './catalog';

import { parseTOML } from 'toml-eslint-parser';

type Scalar = boolean | number | string;
export interface Field {
  label: string;
  description?: string;
  widget?: string;
  key: string;
  start: number;
  end: number;
  original: Scalar;
  value: null | Scalar;
  float: boolean;
}

/** 仅映射模板指定的已有标量，保留数组、内联表与其他未声明节点。 */
export function editableFields(file: SettingsFile, content: string): Field[] {
  const ui = file.ui;
  if (!ui || Object.keys(ui.fields).length === 0) return [];
  const fields: Field[] = [];
  const { fields: definitions, named_tables: named } = ui;
  function collect(pair: AST.TOMLKeyValue, table: (number | string)[]) {
    const value = pair.value;
    if (value.type !== 'TOMLValue' || value.value instanceof Date) return;
    if (
      typeof value.value === 'number' &&
      (!Number.isFinite(value.value) || (value.kind === 'integer' && !Number.isSafeInteger(value.value)))
    )
      return;
    const path = [...table, ...pair.key.keys.map((key) => (key.type === 'TOMLBare' ? key.name : key.value))];
    const name = named ? path.shift() : undefined;
    if (named && (typeof name !== 'string' || path.length === 0)) return;
    if (path.some((key) => typeof key !== 'string' || key.includes('.'))) return;
    const key = path.join('.');
    if (!Object.hasOwn(definitions, key)) return;
    const field = definitions[key];
    if (!field) return;
    const label = field.title || key;
    fields.push({
      key,
      label: named ? `${name} · ${label}` : label,
      description: field.description,
      widget: field.widget,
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
  if (field.widget === 'credential' && !/^[A-Za-z_][A-Za-z0-9_]*$/.test(String(value)))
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
