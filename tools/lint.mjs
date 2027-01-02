import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = process.cwd();
const ignoredDirs = new Set(['.git', '.publish-runtime', 'node_modules', 'target', 'assets', 'local-gen']);

function walk(directory, files = []) {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (!ignoredDirs.has(entry.name)) walk(path.join(directory, entry.name), files);
    } else if (/\.(?:mjs|js)$/.test(entry.name)) {
      files.push(path.join(directory, entry.name));
    }
  }
  return files;
}

let failed = 0;
for (const file of walk(root)) {
  const result = spawnSync(process.execPath, ['--check', file], { cwd: root, encoding: 'utf8' });
  if (result.status !== 0) {
    failed += 1;
    console.error(`FAIL ${path.relative(root, file)}\n${result.stderr}`);
  }
}

if (failed) process.exit(1);
console.log(`PASS  Lint.1 JavaScript 语法检查通过（${walk(root).length} 个文件）`);
