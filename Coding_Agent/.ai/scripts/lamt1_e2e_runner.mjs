/**
 * LamT1_Agent_Coding Universal Playwright E2E Runner (0-Token Script).
 *
 * Resolves the Playwright package from local workspace / frontend node_modules,
 * executes either a targeted smoke check against a local allowlisted URL or a
 * custom E2E verification script, and writes a structured JSON report + screenshots
 * into the task workspace directory (.ai/workspace/<TASK-ID>/e2e/).
 */

import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  assertLocalTargetUrl,
  attachRuntimeErrorCollectors,
  captureEvidence,
  detectLocalDevServers,
  getExtraHeadersFromEnv,
  isHeadlessMode,
  redactHeaders,
} from './lamt1_e2e_helpers.mjs';

function parseArgs(argv) {
  const args = {
    script: '',
    url: '',
    artifactDir: '',
    reportPath: '',
    detectOnly: false,
    allowHttpErrors: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const cur = argv[i];
    if (cur === '--script' && argv[i + 1]) args.script = argv[++i];
    else if (cur === '--url' && argv[i + 1]) args.url = argv[++i];
    else if (cur === '--artifact-dir' && argv[i + 1]) args.artifactDir = argv[++i];
    else if (cur === '--report' && argv[i + 1]) args.reportPath = argv[++i];
    else if (cur === '--detect-only') args.detectOnly = true;
    else if (cur === '--allow-http-errors') args.allowHttpErrors = true;
  }
  return args;
}

function resolvePlaywright(searchRoots) {
  for (const root of searchRoots) {
    if (!root) continue;
    for (const pkg of ['playwright', '@playwright/test']) {
      try {
        const req = createRequire(path.join(root, 'package.json'));
        const mod = req(pkg);
        if (mod && mod.chromium) {
          return mod;
        }
      } catch {
        // Try next package / candidate root
      }
    }
  }
  throw new Error(
    'LAMT1_E2E_PLAYWRIGHT_NOT_FOUND: Install playwright or @playwright/test in frontend/ or set NODE_PATH.',
  );
}

function writeReport(reportPath, payload) {
  if (!reportPath) return;
  fs.mkdirSync(path.dirname(reportPath), { recursive: true });
  fs.writeFileSync(reportPath, JSON.stringify(payload, null, 2), 'utf-8');
}

async function main() {
  const startedAt = Date.now();
  const args = parseArgs(process.argv.slice(2));

  if (args.detectOnly) {
    const servers = await detectLocalDevServers();
    const out = { tool: 'lamt1-e2e-detect', servers, count: servers.length };
    process.stdout.write(`${JSON.stringify(out, null, 2)}\n`);
    return 0;
  }

  const targetUrl = args.url ? assertLocalTargetUrl(args.url) : '';
  const artifactDir = args.artifactDir || path.resolve(process.cwd(), '.e2e-artifacts');
  const reportPath = args.reportPath || path.join(artifactDir, 'e2e-report.json');
  const extraHeaders = getExtraHeadersFromEnv();
  const headless = isHeadlessMode();

  const searchRoots = [
    process.env.LAMT1_E2E_FRONTEND_DIR || '',
    process.cwd(),
    path.resolve(process.cwd(), 'frontend'),
    path.resolve(process.cwd(), 'app', 'frontend'),
    path.resolve(process.cwd(), '..', 'frontend'),
    path.resolve(process.cwd(), '..', 'app', 'frontend'),
    path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')),
  ];

  let pw;
  try {
    pw = resolvePlaywright(searchRoots);
  } catch (err) {
    const payload = {
      tool: 'lamt1-e2e-runner',
      status: 'BLOCKED',
      passed: false,
      headless,
      target_url: targetUrl,
      error: String(err.message || err),
      checks_executed: 0,
      duration_ms: Date.now() - startedAt,
    };
    writeReport(reportPath, payload);
    process.stdout.write(`${JSON.stringify(payload, null, 2)}\n`);
    return 1;
  }

  const browser = await pw.chromium.launch({ headless });
  const context = await browser.newContext({ extraHTTPHeaders: extraHeaders });
  const page = await context.newPage();
  const collector = attachRuntimeErrorCollectors(page);

  let screenshots = [];
  let checksExecuted = 0;
  let customResult = null;
  let runtimeError = '';

  try {
    if (args.script) {
      const modUrl = pathToFileURL(path.resolve(args.script)).href;
      const mod = await import(modUrl);
      if (typeof mod.default !== 'function' && typeof mod.runE2E !== 'function') {
        throw new Error('E2E script must export default async function or runE2E({ page, targetUrl, artifactDir, helpers })');
      }
      const fn = mod.runE2E || mod.default;
      customResult = await fn({
        page,
        context,
        targetUrl,
        artifactDir,
        helpers: { captureEvidence, assertLocalTargetUrl, detectLocalDevServers },
      });
      checksExecuted = Number(customResult?.checksExecuted ?? 1);
      if (Array.isArray(customResult?.screenshots)) {
        screenshots = customResult.screenshots;
      }
    } else if (targetUrl) {
      const resp = await page.goto(targetUrl, { waitUntil: 'networkidle', timeout: 30000 });
      checksExecuted = 1;
      if (!resp || resp.status() >= 400) {
        runtimeError = `HTTP status ${resp ? resp.status() : 'NO_RESPONSE'} on ${targetUrl}`;
      }
      screenshots = await captureEvidence(page, artifactDir, 'smoke');
    } else {
      throw new Error('Either --url or --script must be provided.');
    }
  } catch (err) {
    runtimeError = String(err?.message || err);
    try {
      const failShot = await captureEvidence(page, artifactDir, 'failure', [
        { label: 'desktop', width: 1440, height: 900 },
      ]);
      screenshots.push(...failShot);
    } catch {
      // Ignore screenshot failure during crash cleanup
    }
  } finally {
    await browser.close();
  }

  const httpFailures = args.allowHttpErrors ? [] : collector.failedRequests;
  const passed =
    checksExecuted > 0 &&
    !runtimeError &&
    collector.consoleErrors.length === 0 &&
    collector.pageErrors.length === 0 &&
    httpFailures.length === 0 &&
    (customResult?.passed !== false);

  const payload = {
    tool: 'lamt1-e2e-runner',
    status: passed ? 'PASS' : 'FAIL',
    passed,
    headless,
    target_url: targetUrl,
    headers_applied: redactHeaders(extraHeaders),
    checks_executed: checksExecuted,
    console_errors: collector.consoleErrors,
    page_errors: collector.pageErrors,
    failed_requests: collector.failedRequests,
    screenshots,
    error: runtimeError || null,
    duration_ms: Date.now() - startedAt,
  };

  writeReport(reportPath, payload);
  process.stdout.write(`${JSON.stringify(payload, null, 2)}\n`);
  return passed ? 0 : 1;
}

main()
  .then((code) => process.exit(code))
  .catch((err) => {
    process.stderr.write(`${String(err?.stack || err)}\n`);
    process.exit(1);
  });
