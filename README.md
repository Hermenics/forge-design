# <img src="plugins/forge-design/assets/logo.png" width="48" alt=""> Forge Design

Forge Design is a reusable design skill package for agent-assisted work across interfaces, prototypes, design systems, presentations, documents, motion, 3D, terminal graphics, and developer handoff.

## Install the plugin

All four clients install the same Forge Design skill and its 27 recipes from the
`hermenics` marketplace. Use the GitHub source below to receive future releases.
If you previously copied the standalone skill, remove that copy from your
client's skills directory to avoid loading two versions.

### ChatGPT Desktop

Install Forge Design for **Codex in ChatGPT Desktop** using the Codex CLI
on the same computer and under the same user account. In a terminal, check
the registered marketplaces:

```sh
codex plugin marketplace list
```

If `hermenics` is missing, register it once:

```sh
codex plugin marketplace add Hermenics/forge-design
```

Registering the marketplace makes the plugin available. Install it and check
that `forge-design@hermenics` shows **installed, enabled**:

```sh
codex plugin add forge-design@hermenics
codex plugin list --marketplace hermenics
```

Quit and reopen ChatGPT Desktop, then start a new **Codex** thread. Type
`$` in the prompt and search for `forge-design` to select the skill.
If the plugin is missing from the public Plugins Directory, use the terminal
steps above. The Git marketplace is a local source for your Codex profile.

To refresh the Git source manually, run `codex plugin marketplace upgrade hermenics`
and restart the app. [ChatGPT plugin documentation](https://developers.openai.com/plugins/build/plugins)

### Claude Desktop

1. Open **Customize → Plugins** in Chat or Cowork.
2. Click **Add** (or **+** under **Personal plugins**) and choose **Add marketplace**.
3. Select **Add from a repository** and enter `https://github.com/Hermenics/forge-design.git`.
4. Open **Hermenics**, select **Forge Design** and click **Install**.
5. Type `/` in a conversation and select the Forge Design skill.

Use the repository marketplace to sync releases. The desktop app manages
its own plugin installation. [Claude plugin documentation](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)

### Codex CLI

Run these commands in a terminal with a recent Codex CLI:

```sh
codex plugin marketplace add Hermenics/forge-design
codex plugin add forge-design@hermenics
codex plugin list --marketplace hermenics
```

Start a new session and select Forge Design or mention `$forge-design` in your prompt.
To refresh the Git marketplace and update the installed plugin, run:

```sh
codex plugin marketplace upgrade hermenics
codex plugin list --marketplace hermenics
```

The list shows the installed version. The CLI supports manual upgrades.
Automatic update notifications depend on the Codex client.

### Claude Code CLI

Run these commands in a terminal:

```sh
claude plugin marketplace add Hermenics/forge-design
claude plugin install forge-design@hermenics
claude plugin list
```

Alternatively, in a Claude Code session (2.1.275 or later), install in one step:

```text
/plugin install forge-design --marketplace Hermenics/forge-design
```

Use `/forge-design:forge-design` followed by your design brief.
To enable automatic updates, open `/plugin`, select **Marketplaces**, choose
**hermenics** and turn on **Auto-update**. Third-party marketplaces default to
manual updates. Claude Code checks for updates after startup. Run
`/reload-plugins` to load updates in the current session.

To update manually from a terminal:

```sh
claude plugin marketplace update hermenics
claude plugin update forge-design@hermenics
```

## Try Forge Design

Invoke Forge Design on its own or ask “What can I try with Forge Design?” to
see [The Welcome](skills/the-welcome/SKILL.md) in your preferred language. Forge Design
uses the available conversation context and defaults to English when the
language is unclear. Pick an example by number or describe your own project. With a brief, Forge Design goes straight
to work and combines the recipes needed for your request.

## Package layout

- `SKILL.md` coordinates the overall workflow.
- `skills/` contains focused recipes for specific design tasks.
- `references/` contains shared guidance used by those recipes.
- `starter-components/` contains reusable implementation scaffolds.

Keep these directories beside `SKILL.md`; the package uses relative links between them. Start with `SKILL.md`, then follow the matching recipe in `skills/`. Some workflows depend on tools provided by the agent host, so check each recipe's compatibility notes before use.

## Publishing a plugin update

Edit the source files at the repository root. For a new release, bump the
same semantic version in both plugin manifests under `plugins/forge-design`.
Stage new source files before rebuilding so Git includes them in the package.

```sh
python3 scripts/package-plugin.py
python3 scripts/package-plugin.py --check
```

Commit the source changes, manifests and generated package together. Both
marketplaces read the repository's default branch. For local testing, replace
`Hermenics/forge-design` with the absolute path to the checkout in the
marketplace add command.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
