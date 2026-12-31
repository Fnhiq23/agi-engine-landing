#!/usr/bin/env node
// 生成 CycloneDX 1.5 SBOM：node platform/sbom.mjs [out.json]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { generateSbom, sbomDigest } from './lib/build.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const out = process.argv[2] || path.join(root, 'sbom.cdx.json');
const sbom = generateSbom(root);
fs.writeFileSync(out, JSON.stringify(sbom, null, 2));
console.log(JSON.stringify({ ok: true, out, components: sbom.components.length, digest: sbomDigest(sbom) }));
