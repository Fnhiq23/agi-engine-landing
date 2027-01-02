import fs from 'node:fs';
import path from 'node:path';

const root = process.cwd();
const files = ['index.html', 'app.html', 'faq.html'];
const packagePath = path.join(root, 'package.json');
const changelogPath = path.join(root, 'CHANGELOG.md');
const sync = process.argv.includes('--sync');

function read(relative) {
  return fs.readFileSync(path.join(root, relative), 'utf8');
}

function fail(message) {
  console.error(`FAIL  sync.${String(failures).padStart(2, '0')} ${message}`);
  failures += 1;
}

let failures = 0;

for (const file of files) {
  const full = path.join(root, file);
  if (!fs.existsSync(full)) {
    fail(`缺少公开 HTML：${file}`);
    continue;
  }
  const text = fs.readFileSync(full, 'utf8');
  if (!/^<!DOCTYPE html>/i.test(text)) fail(`${file} 缺少 HTML5 doctype`);
  if (!/<meta[^>]+charset=["'][^"']+["']/i.test(text)) fail(`${file} 缺少 charset`);
  if (!/<meta[^>]+name=["']referrer["']/i.test(text)) fail(`${file} 缺少 referrer 策略`);
  if (!/<title[^>]*>/i.test(text)) fail(`${file} 缺少 title`);
  if (text.includes('internal/')) fail(`${file} 引用了公开工程外路径 internal/`);
}

const changelog = fs.existsSync(changelogPath) ? read('CHANGELOG.md') : '';
const latest = changelog.match(/^## (v\d+\.\d+(?:\.\d+)?)/m)?.[1];
if (!latest) {
  fail('CHANGELOG.md 未声明最新版本');
} else {
  const numeric = latest.slice(1);
  const packageJson = JSON.parse(read('package.json'));
  if (sync) {
    packageJson.version = numeric.includes('.') && numeric.split('.').length === 3
      ? numeric
      : `${numeric}.0`;
    fs.writeFileSync(packagePath, `${JSON.stringify(packageJson, null, 2)}\n`);
  }

  const currentPackage = JSON.parse(read('package.json'));
  const majorMinor = latest.slice(1).split('.').slice(0, 2).join('.');
  if (!currentPackage.version.startsWith(`${majorMinor}.`)) {
    fail(`package.json 版本 ${currentPackage.version} 与 CHANGELOG 最新版本 ${latest} 不一致`);
  }

  const minor = latest.match(/^v\d+\.(\d+)/)?.[1];
  if (minor) {
    if (sync) {
      const indexPath = path.join(root, 'index.html');
      let indexText = fs.readFileSync(indexPath, 'utf8');
      indexText = indexText.replace(/v5\.07/g, `v5.${minor}`);
      fs.writeFileSync(indexPath, indexText);

      const appPath = path.join(root, 'app.html');
      let appText = fs.readFileSync(appPath, 'utf8');
      appText = appText.replace(/data-build-version>v5\.05</g, `data-build-version>v5.${minor}<`);
      appText = appText.replace(/build v5\.05/g, `build v5.${minor}`);
      fs.writeFileSync(appPath, appText);
    }

    const indexText = read('index.html');
    const appText = read('app.html');
    if (!indexText.includes(`v5.${minor}`)) fail(`index.html 缺少当前版本 v5.${minor}`);
    if (!appText.includes(`v5.${minor}`)) fail(`app.html 缺少当前版本 v5.${minor}`);
  }
}

if (failures) {
  console.error(`\n[MEM/1.0] public HTML gate: ${failures} failed`);
  process.exit(1);
}

console.log(`PASS  HTML.1 三份公开 HTML结构与公开路径检查通过（${latest || 'unknown'}）`);
