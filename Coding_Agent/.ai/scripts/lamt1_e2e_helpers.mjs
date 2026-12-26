/**
 * LamT1_Agent_Coding E2E Browser Verification Helpers (0-Token Utility Module).
 *
 * Provides safe local dev-server discovery (localhost/127.0.0.1 allowlist only),
 * secret-safe header loading from environment variables, multi-viewport evidence
 * capture, and runtime console/page/HTTP error collection.
 */

import fs from 'node:fs';
import http from 'node:http';
import https from 'node:https';
import path from 'node:path';

export const ALLOWED_LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '::1']);
export const DEFAULT_DEV_PORTS = [5173, 3000, 4173, 8080, 8000];
export const SENSITIVE_HEADER_KEYS = new Set([
  'authorization',
  'cookie',
  'set-cookie',
  'x-api-key',
  'proxy-authorization',
]);

export function assertLocalTargetUrl(rawUrl) {
  let parsed;
  try {
    parsed = new URL(rawUrl);
  } catch {
    throw new Error(`LAMT1_E2E_INVALID_URL: Cannot parse URL '${rawUrl}'`);
  }
  if (!['http:', 'https:'].includes(parsed.protocol)) {
    throw new Error(`LAMT1_E2E_SSRF_BLOCKED: Protocol '${parsed.protocol}' is not allowed`);
  }
  const host = parsed.hostname.toLowerCase();
  if (!ALLOWED_LOCAL_HOSTS.has(host)) {
    throw new Error(
      `LAMT1_E2E_SSRF_BLOCKED: Host '${host}' is outside local allowlist (localhost, 127.0.0.1, ::1)`,
    );
  }
  return parsed.toString();
}

function probePort(port, host = '127.0.0.1', timeoutMs = 800) {
  return new Promise((resolve) => {
    const req = http.request(
      { host, port, path: '/', method: 'GET', timeout: timeoutMs },
      (res) => {
        res.resume();
        resolve({ url: `http://${host}:${port}`, status: res.statusCode ?? 0 });
      },
    );
    req.on('timeout', () => {
      req.destroy();
      resolve(null);
    });
    req.on('error', () => resolve(null));
    req.end();
  });
}

export async function detectLocalDevServers(ports = DEFAULT_DEV_PORTS) {
  const results = await Promise.all(ports.map((port) => probePort(port)));
  return results.filter((entry) => entry !== null);
}

export function getExtraHeadersFromEnv() {
  const headers = {};
  const singleName = process.env.LAMT1_E2E_HEADER_NAME;
  const singleValue = process.env.LAMT1_E2E_HEADER_VALUE;
  if (singleName && singleValue) {
    headers[singleName] = singleValue;
  }
  const rawJson = process.env.LAMT1_E2E_EXTRA_HEADERS;
  if (rawJson) {
    const parsed = JSON.parse(rawJson);
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
      for (const [k, v] of Object.entries(parsed)) {
        headers[k] = String(v);
      }
    }
  }
  return headers;
}

export function redactHeaders(headers) {
  const safe = {};
  for (const [k, v] of Object.entries(headers || {})) {
    safe[k] = SENSITIVE_HEADER_KEYS.has(k.toLowerCase()) ? '[REDACTED]' : v;
  }
  return safe;
}

export function attachRuntimeErrorCollectors(page) {
  const collector = {
    consoleErrors: [],
    pageErrors: [],
    failedRequests: [],
  };
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      collector.consoleErrors.push(msg.text());
    }
  });
  page.on('pageerror', (err) => {
    collector.pageErrors.push(String(err?.message || err));
  });
  page.on('response', (res) => {
    if (res.status() >= 400) {
      collector.failedRequests.push({
        url: res.url(),
        status: res.status(),
        method: res.request().method(),
      });
    }
  });
  return collector;
}

export async function captureEvidence(
  page,
  artifactDir,
  name,
  viewports = [
    { label: 'desktop', width: 1440, height: 900 },
    { label: 'mobile', width: 375, height: 812 },
  ],
) {
  fs.mkdirSync(artifactDir, { recursive: true });
  const saved = [];
  for (const vp of viewports) {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    const fileName = `${name}-${vp.label}.png`;
    const fullPath = path.join(artifactDir, fileName);
    await page.screenshot({ path: fullPath, fullPage: true });
    saved.push(fullPath);
  }
  return saved;
}

export function isHeadlessMode() {
  return process.env.LAMT1_E2E_HEADLESS !== '0';
}

export function createHttpsAgentSafe() {
  return https.globalAgent;
}
