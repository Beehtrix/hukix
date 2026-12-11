"use strict";

// Hukix for VS Code — a thin launcher over the Hukix CLI.
// The agent itself lives in the terminal (that is where its approvals,
// streaming and REPL belong); this extension wires it into the editor:
// open it, review the current diff, or start a one-prompt build.

const vscode = require("vscode");
const { launchArgs, shellQuote } = require("./helpers");

function workspaceCwd() {
  const folders = vscode.workspace.workspaceFolders;
  return folders && folders.length ? folders[0].uri.fsPath : undefined;
}

function launch(extraArgs, name) {
  const cfg = vscode.workspace.getConfiguration("hukix");
  const terminal = vscode.window.createTerminal({
    name: name || "Hukix",
    cwd: workspaceCwd(),
  });
  const parts = launchArgs(cfg.get("command"), cfg, extraArgs || []);
  terminal.sendText(parts.join(" "));
  terminal.show();
  return terminal;
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand("hukix.open", () => launch([], "Hukix"))
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("hukix.review", () =>
      launch(["--review"], "Hukix Review"))
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("hukix.buildPrompt", async () => {
      const prompt = await vscode.window.showInputBox({
        prompt: "What should Hukix build?",
        placeHolder: "e.g. a landing page for a coffee shop with pricing and contact form",
      });
      if (!prompt) return;
      launch([shellQuote(prompt)], "Hukix Build");
    })
  );
}

function deactivate() {}

module.exports = { activate, deactivate, shellQuote };
