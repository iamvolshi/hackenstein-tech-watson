import { mkdir, access, open, appendFile, readFile } from 'node:fs/promises';
import { constants } from 'node:fs';
import type { FileSystemAdapter } from './file-system-adapter.js';

export class NodeFileSystemAdapter implements FileSystemAdapter {
  async ensureDirectory(path: string): Promise<void> {
    await mkdir(path, { recursive: true });
  }

  async fileExists(path: string): Promise<boolean> {
    try {
      await access(path, constants.F_OK);
      return true;
    } catch {
      return false;
    }
  }

  async createFile(path: string): Promise<void> {
    const handle = await open(path, 'w');
    await handle.close();
  }

  async readFile(path: string): Promise<string> {
    return await readFile(path, 'utf-8');
  }

  async appendFile(path: string, content: string): Promise<void> {
    await appendFile(path, content, 'utf-8');
  }
}
