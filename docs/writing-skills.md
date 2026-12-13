# Writing skills

A skill is a reusable piece of know-how the agent pulls in when a task
matches it: a checklist, a procedure, a house style. Skills live in the
project, in `.hukix/skills/`, or in `~/.hukix/skills/` for use across
projects. The model loads one on demand with
the `use_skill` tool. This guide covers the format, the four worked
examples that ship in this repo, how to test a skill locally, and the
mistakes that keep a skill from ever firing.

Four complete examples ship in this repo, under `.hukix/skills/`:

- `release-notes` — draft release notes from git history and the
  CHANGELOG when a release is cut.
- `test-writing` — write selftests for a Hukix change with the
  scripted mock provider and a temp project root.
- `backend-patterns` — build or review backend APIs, data access,
  caching, auth and background jobs. This one is adapted for Hukix
  from the ECC `backend-patterns` skill (affaan-m/ECC): the ECC
  patterns (resource URLs, handler/service/repository layering,
  N+1 avoidance, cache-aside, centralised errors, per-resource
  authorisation, shared-store rate limiting, queues with backoff,
  structured logs) rewritten for the Flask, FastAPI, Express and
  Next.js scaffolds Hukix ships, with a Hukix verification step
  (project tests, endpoint error paths, `loophalt_scan`) instead
  of the ECC Node/Next-only examples.
- `change-impact` — perform evidence-based impact analysis for a
  Hukix change before and after it: blast radius, rollback and
  post-change alignment.

Load any one in a session with `use_skill` and read it as the
finished article before writing your own.

## The SKILL.md format

A skill is one Markdown file, in either of two layouts:

```
.hukix/skills/<name>/SKILL.md      # folder layout — the skill may
                                      # carry supporting files beside it
.hukix/skills/<name>.md            # flat layout — one file, no extras
```

Both layouts also work under `~/.hukix/skills/`. Both layouts also work inside a plugin bundle's `skills/` folder, registering namespaced `<plugin>:<name>` (see Plugin bundles in [cli-reference.md](cli-reference.md)). User-level skills
load first; a project skill with the same effective name (frontmatter
`name`, or the folder/file name when absent) replaces the user-level
skill completely. Other user-level skills remain available. A missing
user directory is fine and is not created by loading skills.
`/skills` shows each loaded skill's source as `project` or `user-level`.

The file starts with a frontmatter block — simple `key: value` lines
between `---` lines. Only two keys are read (there is no YAML
dependency, and unknown keys are ignored):

```markdown
---
name: release-notes
description: Draft release notes from git history and the CHANGELOG when a release is cut
---

Step 1: ...
```

- `name` — the name the model passes to `use_skill`. If it is missing,
  the folder or file name is used instead, so be explicit anyway: a
  rename of the file should not silently rename the skill.
- `description` — one short line saying **when the skill applies**.
  This is the only part of the skill the model sees before loading it
  (see below), so write it as a trigger: "Use when …", "Draft … when …".
  A file with no frontmatter still loads; its description is empty and
  the model has almost nothing to match on.

Everything after the frontmatter is the body: the instructions the
model follows once it loads the skill. Write it as numbered steps with
concrete commands and file paths, not prose about the topic. A body
longer than 16,000 characters is truncated when loaded, so keep it
tight — move reference material into supporting files instead of
bloating the body.

### Supporting files and scripts

In the folder layout, the skill may carry extra files next to
`SKILL.md` — a checklist, a template, a helper script — and the body
refers to them by path relative to the skill folder. The model reads
them with the normal file tools (or runs a script with `run_shell`)
when the skill says to. Only `SKILL.md` itself is loaded by
`use_skill`; supporting files stay out of context until the skill
asks for them, which is the point — the body is the index, the files
are the detail.

## Skill vs slash command

Skills and custom slash commands both live under `.hukix/` and both
carry reusable instructions, but they are invoked differently:

| | Skill | Slash command |
|---|---|---|
| Lives in | `.hukix/skills/` or `~/.hukix/skills/` | `.hukix/commands/*.md` or `~/.hukix/commands/*.md` |
| Invoked by | the model, with `use_skill`, when a task matches the skill's description | the user, by typing `/name` in the REPL |
| Trigger | the one-line description in the system-prompt catalogue | the user typing the name |
| Arguments | none — the body is fixed instructions | `$ARGUMENTS` and `$1`..`$9` are substituted from the invocation |
| Frontmatter | `name` + `description` | none — the whole file is the prompt template |

Commands follow the same user-first, project-wins rule, using the
filename stem as the command name. `/help` shows each command's source.
`/clear` reloads both locations for skills and commands, so edits and
new project overrides take effect without restarting the session.

Rule of thumb: if the knowledge should be pulled in on its own
whenever the work calls for it — a procedure, a checklist, a house
style — write a skill. If it is an action the user explicitly asks
for by name — "summarise this file", "draft the weekly report" —
write a slash command. A skill the model never loads is a dead file;
a command nobody types is the same. Pick the one whose trigger
actually fires.

## Installing a pack from a git URL

A repository of skills (and custom commands) can be installed as a
pack instead of copying files by hand:

```bash
hukix skills install https://github.com/me/my-skills          # into ~/.hukix/skills/my-skills
hukix skills install https://github.com/me/my-skills --project  # into this project's .hukix/skills/
hukix skills list            # installed packs and their source URLs
hukix skills update my-skills  # git pull --ff-only, then re-validate
hukix skills remove my-skills
```

The pack name is the URL's last component (`--name NAME` overrides
it), an existing pack is only replaced with `--force`, and a
repository containing no `SKILL.md` and no `commands/*.md` files is
rejected without installing anything. Inside the pack, `<skill>/SKILL.md`,
`skills/<skill>/SKILL.md`, `.hukix/skills/<skill>/SKILL.md`, a
root `SKILL.md`, and `commands/<name>.md` layouts are all
discovered by the loaders, with the usual project-over-user
precedence.

## Testing a skill locally

A skill is ready when it loads, it fires, and it changes what the
model does. Check all three in under a minute:

1. **It loads.** Drop the file into `.hukix/skills/` and run
   `/skills` in a session — the name and description should be listed.
   If it is missing, check the layout (folder needs a `SKILL.md`
   inside it) and the frontmatter (a `---` block at the very top).
2. **It fires.** Start a session and give the model a task that
   matches the description — or tell it outright to load the skill
   with `use_skill`. `HUKIX_DEBUG=1` prints the effective system
   prompt at startup, so you can see the one-line catalogue entry the
   model actually matched on.
3. **It changes the work.** Give the model the same task with the
   skill file moved away and compare: if the output is identical, the
   body is restating what the model already does — make it more
   specific (exact commands, exact files, exact output format).
4. **It survives edits.** Skills are re-read on `/clear`, so edit the
   file and `/clear` instead of restarting the session.

The repo's own selftests exercise the shipped examples: they load
`.hukix/skills/` from the repo root and check each example parses,
has a one-line description, and returns its body through `use_skill`.
Run them with `python3 tests/selftest.py`. A new skill that ships in
a repo deserves the same treatment — a test that loads it and asserts
on its name, description and key steps, so a bad edit fails loudly.

## Common mistakes

- **Oversized description.** Every skill's description rides in the
  system prompt of every session, one line per skill. A three-line
  description bloats every prompt and still does not teach the model
  anything — the body is where the detail lives. One short line,
  stating when the skill applies.
- **Missing trigger.** A description that says what the skill *is*
  ("Notes about releases") instead of when to use it ("Draft release
  notes … when a release is cut") never matches a task. The model
  cannot see the body until it loads the skill, so the description
  is the whole trigger. Write it as a condition, not a label.
- **Missing name.** Without `name:` in the frontmatter the skill
  takes the folder or file name. That works until someone renames
  the file — then every reference to the old name breaks. Set the
  name explicitly.
- **Body too long.** Bodies over 16,000 characters are truncated on
  load, silently cutting the steps the model needs most. Split the
  detail into supporting files and keep the body to the steps.
- **Frontmatter typos.** Only `name` and `description` are read, and
  only as `key: value` lines inside the opening `---` block. A
  misspelt key or a missing closing `---` is ignored, not reported —
  the skill loads with an empty description and never fires.
- **Secrets in a skill.** Skills are plain text in the repo, loaded
  into the model context. Never put keys, tokens or credentials in
  one — reference the environment variable or config file instead.
