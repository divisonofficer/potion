#!/usr/bin/env node
import readline from "node:readline";
import { loginOpenAICodex } from "@mariozechner/pi-ai/oauth";

function emit(obj) {
  process.stdout.write(`${JSON.stringify(obj)}\n`);
}

const manualQueue = [];
let resolveManual = null;
let rejectManual = null;
let manualTimer = null;

function clearManualWait() {
  if (manualTimer) {
    clearTimeout(manualTimer);
    manualTimer = null;
  }
  resolveManual = null;
  rejectManual = null;
}

function waitManualInput(timeoutMs = 10 * 60 * 1000) {
  if (manualQueue.length > 0) {
    return Promise.resolve(manualQueue.shift());
  }
  return new Promise((resolve, reject) => {
    resolveManual = resolve;
    rejectManual = reject;
    manualTimer = setTimeout(() => {
      clearManualWait();
      reject(new Error("manual_input_timeout"));
    }, timeoutMs);
  });
}

function pushManualInput(value) {
  const text = String(value ?? "").trim();
  if (!text) return;
  if (resolveManual) {
    const resolve = resolveManual;
    clearManualWait();
    resolve(text);
    return;
  }
  manualQueue.push(text);
}

const rl = readline.createInterface({
  input: process.stdin,
  crlfDelay: Infinity,
});

rl.on("line", (line) => {
  const raw = String(line ?? "").trim();
  if (!raw) return;
  try {
    const msg = JSON.parse(raw);
    if (msg?.type === "manual_code") {
      pushManualInput(msg.value);
      return;
    }
  } catch {
    // fallback: treat line as manual input
  }
  pushManualInput(raw);
});

async function run() {
  emit({ type: "started" });
  try {
    const creds = await loginOpenAICodex({
      onAuth: (info) => {
        emit({
          type: "auth_url",
          url: info?.url ?? "",
          instructions: info?.instructions ?? "",
        });
      },
      onPrompt: async (prompt) => {
        emit({
          type: "prompt",
          message: prompt?.message ?? "Paste redirect URL or code",
        });
        return await waitManualInput();
      },
      onManualCodeInput: async () => {
        emit({
          type: "prompt",
          message: "Paste redirect URL or code",
        });
        return await waitManualInput();
      },
      onProgress: (message) => {
        emit({ type: "progress", message: String(message ?? "") });
      },
    });
    emit({ type: "success", credentials: creds ?? null });
    process.exit(0);
  } catch (err) {
    emit({
      type: "error",
      message: err instanceof Error ? err.message : String(err),
    });
    process.exit(1);
  }
}

run();
