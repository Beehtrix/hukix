"use strict";

function shellQuote(text, platform = process.platform) {
  if (platform === "win32") {
    return "'" + text.replace(/'/g, "''") + "'";
  }
  return "'" + text.replace(/'/g, "'\\''") + "'";
}

function baseArgs(config) {
  const args = [];
  const provider = config.get("provider");
  const model = config.get("model");
  if (provider) args.push("--provider", provider);
  if (model) args.push("--model", model);
  return args;
}

function launchArgs(command, config, extraArgs = []) {
  return [command || "nexvora"].concat(baseArgs(config), extraArgs);
}

module.exports = { baseArgs, launchArgs, shellQuote };
