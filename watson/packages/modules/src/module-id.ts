export type ModuleId = string & { readonly __brand: 'ModuleId' };

export function createModuleId(value: string): ModuleId {
  return value as ModuleId;
}
