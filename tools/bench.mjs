const base = process.argv.find((arg) => arg.startsWith('--base='))?.slice(7)
  || process.env.AGI_BENCH_BASE
  || 'http://127.0.0.1:3000';

try {
  const response = await fetch(`${base}/healthz`);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const rounds = [1, 4, 16, 64];
  for (const concurrency of rounds) {
    const start = performance.now();
    await Promise.all(Array.from({ length: concurrency }, () => fetch(`${base}/healthz`)));
    const elapsed = performance.now() - start;
    console.log(`c=${concurrency} healthz parallel: ${(elapsed / concurrency).toFixed(2)} ms/request`);
  }
  console.log(`PASS  Bench.1 环境可达：${base}`);
} catch (error) {
  console.error(`FAIL  Bench.1 基准服务不可达：${error.message}`);
  process.exit(1);
}
