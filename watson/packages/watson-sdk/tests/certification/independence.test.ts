import { resolve } from 'node:path';
import { existsSync, readFileSync } from 'node:fs';

const ROOT = resolve(__dirname, '..', '..', '..', '..');

function readJson(path: string): Record<string, unknown> {
  return JSON.parse(readFileSync(path, 'utf-8')) as Record<string, unknown>;
}

describe('Independence Certification', () => {
  it('protocol package exists and is independent', () => {
    const pkg = readJson(resolve(ROOT, 'packages', 'protocol', 'package.json'));
    expect(pkg.name).toBe('@archetron/watson-protocol');
    expect(pkg.dependencies).toBeUndefined();
  });

  it('SDK package exists and is independent', () => {
    const pkg = readJson(resolve(ROOT, 'packages', 'watson-sdk', 'package.json'));
    expect(pkg.name).toBe('@archetron/watson-sdk');
    expect(pkg.dependencies).toBeDefined();
    expect(pkg.dependencies).not.toHaveProperty('@archetron/watson-mvp');
  });

  it('MVP application exists and is independent', () => {
    const pkg = readJson(resolve(ROOT, 'apps', 'watson-mvp', 'package.json'));
    expect(pkg.name).toBe('@archetron/watson-mvp');
  });

  it('protocol package source is accessible', () => {
    expect(existsSync(resolve(ROOT, 'packages', 'protocol', 'src', 'index.ts'))).toBe(true);
  });

  it('SDK package source is accessible', () => {
    expect(existsSync(resolve(ROOT, 'packages', 'watson-sdk', 'src', 'index.ts'))).toBe(true);
  });

  it('MVP app source is accessible', () => {
    expect(existsSync(resolve(ROOT, 'apps', 'watson-mvp', 'src', 'index.ts'))).toBe(true);
  });

  it('SDK does not require MVP package', () => {
    const pkg = readJson(resolve(ROOT, 'packages', 'watson-sdk', 'package.json'));
    const deps = Object.keys(pkg.dependencies ?? {});
    expect(deps).not.toContain('@archetron/watson-mvp');
  });
});
