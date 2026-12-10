import { defineConfig } from "@playwright/test";
import { readFileSync } from "node:fs";
import { createHash, X509Certificate } from "node:crypto";
import path from "node:path";

const privateMode = process.env.PRIVATE_BROWSER_CHECKS === "1";
const production = process.env.RC_PRODUCTION === "1";
const size = (width, height) => ({ viewport: { width, height } });
const privateArgs = privateMode ? (() => {
  const certificate = new X509Certificate(readFileSync(path.join(process.env.PRIVATE_TLS_DIR, "server.crt")));
  const publicKey = certificate.publicKey.export({ type: "spki", format: "der" });
  const pin = createHash("sha256").update(publicKey).digest("base64");
  return ["--no-proxy-server", "--host-resolver-rules=MAP razorrecon.test 127.0.0.1",
    "--ignore-certificate-errors-spki-list=" + pin];
})() : [];

export default defineConfig({
  testDir: "./tests/browser",
  outputDir: privateMode ? "./test-results/private-run" : "./test-results/runs",
  workers: 1,
  use: {
    baseURL: privateMode ? "https://razorrecon.test:8443" : "http://127.0.0.1:4177",
    ...(process.env.PLAYWRIGHT_CHANNEL && { channel: process.env.PLAYWRIGHT_CHANNEL }),
    launchOptions: { args: privateArgs },
  },
  projects: privateMode ? [{ name: "private", testMatch: /private\.spec\.js$/, use: size(1440, 1000) }] : [
    { name: "desktop", testMatch: /(site|audit)\.spec\.js$/, use: size(1440, 960) },
    { name: "tablet", testMatch: /(site|audit)\.spec\.js$/, use: size(820, 1024) },
    { name: "mobile", testMatch: /(site|audit)\.spec\.js$/, use: size(390, 844) },
  ],
  webServer: privateMode ? undefined : {
    command: "node node_modules/vite/bin/vite.js " + (production ? "preview " : "") + "--host 127.0.0.1 --port 4177 --strictPort",
    url: "http://127.0.0.1:4177",
  },
});
