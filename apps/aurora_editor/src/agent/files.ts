import type { AssetFile } from '../shared/plan';

export function fileTitle(file: AssetFile | undefined) {
  return file?.ui.fields.system_prompt ? '系统提示词' : file?.ui.title;
}
