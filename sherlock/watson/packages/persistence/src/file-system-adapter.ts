export interface FileSystemAdapter {
  ensureDirectory(path: string): Promise<void>;
  fileExists(path: string): Promise<boolean>;
  createFile(path: string): Promise<void>;
  readFile(path: string): Promise<string>;
  appendFile(path: string, content: string): Promise<void>;
}
