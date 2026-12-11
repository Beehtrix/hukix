"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");

const { baseArgs, launchArgs, shellQuote } = require("../helpers");

function config(values = {}) {
  return { get: (key) => values[key] };
}

test("shellQuote protects POSIX shell substitutions and special text", () => {
  assert.equal(shellQuote("$(touch /tmp/pwn)", "linux"), "'$(touch /tmp/pwn)'");
  assert.equal(shellQuote("`id`", "darwin"), "'`id`'");
  assert.equal(shellQuote("don't", "linux"), "'don'\\''t'");
  assert.equal(shellQuote("first\nsecond", "linux"), "'first\nsecond'");
});

test("shellQuote keeps the existing PowerShell quoting behavior", () => {
  assert.equal(shellQuote("$(Get-Item .)", "win32"), "'$(Get-Item .)'");
  assert.equal(shellQuote("`Get-Location`", "win32"), "'`Get-Location`'");
  assert.equal(shellQuote("don't", "win32"), "'don''t'");
  assert.equal(shellQuote("first\nsecond", "win32"), "'first\nsecond'");
});

test("baseArgs includes only configured provider and model values", () => {
  assert.deepEqual(baseArgs(config()), []);
  assert.deepEqual(baseArgs(config({ provider: "openai" })), ["--provider", "openai"]);
  assert.deepEqual(baseArgs(config({ model: "gpt-test" })), ["--model", "gpt-test"]);
  assert.deepEqual(baseArgs(config({ provider: "ollama", model: "qwen" })), [
    "--provider",
    "ollama",
    "--model",
    "qwen",
  ]);
});

test("launchArgs preserves normal command assembly and fallback", () => {
  assert.deepEqual(launchArgs("python nexvora.py", config(), ["--review"]), [
    "python nexvora.py",
    "--review",
  ]);
  assert.deepEqual(launchArgs("", config({ provider: "openrouter", model: "m" }), ["build"]), [
    "nexvora",
    "--provider",
    "openrouter",
    "--model",
    "m",
    "build",
  ]);
});
