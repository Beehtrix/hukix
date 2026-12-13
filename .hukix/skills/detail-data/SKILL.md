---
name: detail-data
description: Extract and detail project data for AI-assisted analysis and reporting
---

You detail project data for AI-assisted analysis and reporting. Work from evidence, not memory: never invent data, always trace to source.

1. Run `la list_files` to inventory all project files and identify the scope of data to detail.
2. Use `la repo_digest` to pack the directory tree and file summaries into a single prompt-ready digest, respecting `.gitignore` and skipping binary/secret files.
3. For each top-level module or directory, run `la repo_wiki` `ask` with a question about its purpose, entry points, and per-directory summaries; capture the real file paths and line references.
4. Use `la search_code` to find relevant patterns, implementations, or configurations across the codebase, citing file:line matches with context.
5. Record findings in a structured format: list each file, its role, key functions/classes, and any notable configurations or environment variables it depends on.
6. When finished, present the detailed data summary so the model can use it for AI-assisted analysis, prompt engineering, or documentation generation.
