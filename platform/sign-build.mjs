#!/usr/bin/env node
// 生成签名构建清单：node platform/sign-build.mjs [--out file]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildAttestation } from './lib/build.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
let out = process.env.AGI_BUILD_ATTESTATION_OUT || path.join(root, '.zk-selfhost-data', 'controlplane', 'build-attestation.json');
const i = args.indexOf('--out');
if (i >= 0 && args[i + 1]) out = path.resolve(args[i + 1]);
const dataPath = path.join(path.dirname(out), 'gateway.json');
fs.mkdirSync(path.dirname(out), { recursive: true });
const r = buildAttestation(root, dataPath);
fs.writeFileSync(out, JSON.stringify(r, null, 2));
console.log(JSON.stringify({ ok: true, out, version: r.manifest.version, artifacts: r.manifest.artifactCount, rootHash: r.manifest.rootHash }));
