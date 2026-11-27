# Install Website Replication v5 into Forge Design

1. Back up your existing `~/forge-design` folder.
2. If using the full ZIP, extract its `forge-design/` directory into your home directory. If using the patch ZIP, extract it into the parent of the existing `forge-design/` folder (normally your home directory), preserving its internal paths. Merge the files; do not nest one forge-design directory inside another.
3. The patch contains the replication subskill, its associated verification reference and its new release evaluation. It does not replace the main `SKILL.md` or any unrelated subskill. The full ZIP uses the exact parent `SKILL.md` supplied in the project.
4. Install the v5 engine dependencies using the commands in `README.md`, and run the bundled unit tests and offline smoke before spending Codex quota on an external benchmark.
5. Invoke Forge Design normally (`$forge-design` in Codex CLI) with an authorized URL. The main skill already routes to `~/forge-design/skills/website-replication/SKILL.md`.
6. For live work, establish the required external network isolation documented in `engine/SECURITY.md` before using the capture engine. The tool does not configure that boundary automatically.
