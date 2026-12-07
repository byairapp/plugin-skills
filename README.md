# byAir Agent Skills

The installable plugin is in [`plugins/byair/`](plugins/byair/). It contains the four skills, manifests for ChatGPT and Claude, the byAir MCP connection, its README, license and icon. See the [plugin README](plugins/byair/README.md) for requirements, supported workflows, privacy, support and manual installation.

## Import with AI — prepare a CSV

Use the standalone [`byair-import` skill](skills/byair-import/SKILL.md) to turn tickets, screenshots, documents, spreadsheets or flight history into a CSV that you download and upload to byAir yourself. CSV preparation needs no byAir Pro subscription, OAuth sign-in, MCP connection or skill installation in an ordinary chat.

For ChatGPT, Claude, Gemini and other ordinary AI chats, copy the [ready-to-use prompt](skills/byair-import/prompt.txt). It links to the [complete instruction file](https://raw.githubusercontent.com/byairapp/plugin-skills/main/skills/byair-import/instructions.txt), which includes all CSV v2 rules, the empty template and the full validator, so the assistant can use one link. If the assistant cannot read the link, attach or paste that file. Code execution and downloadable attachments depend on the AI client; the assistant must report unavailable checks or file creation honestly.

Separate resources: [format reference](skills/byair-import/references/format.md), [CSV template](skills/byair-import/assets/template.csv), [Python validator](skills/byair-import/scripts/validate.py). For a local agent, copy the complete `skills/byair-import/` folder into its skills directory. The CSV requires byAir CSV v2 support; server acceptance and completed import are separate from file preparation.

The standalone CSV skill lives outside the MCP plugin bundle. Its validator and template match the backend CSV v2 sources; the English instruction adapts the same rules for ordinary chats.

## Directory source

For the Claude plugin bundle, use this repository, branch `main`, and plugin folder `plugins/byair`. Submit the remote MCP server as a separate connector.

OpenAI uses a ZIP built from the same plugin folder. The build scripts stay in `scripts/` outside the installable plugin and are developer utilities, not plugin runtime commands.

## Build and validate

Run from the repository root:

```sh
python3 scripts/package_plugin.py
python3 scripts/package_plugin.py --check
python3 scripts/package_skills.py
python3 scripts/package_skills.py --check
claude plugin validate ./plugins/byair
```

The OpenAI ZIP and standalone skill ZIPs are written to `dist/`. Keep reviewer credentials in private portal fields and out of repository files and archives.

Regenerate the single-file CSV instruction after changing its skill, format reference, template or validator:

```sh
python3 scripts/build_import_instructions.py
python3 scripts/build_import_instructions.py --check
python3 -m unittest discover -s skills/byair-import/scripts -p '*_test.py'
```

The generator and validator use Python 3.9+; timezone validation also needs IANA timezone data. The existing plugin packaging commands above package only the four MCP skills.

## License

The skills and package are licensed under [MIT](LICENSE). Access to the hosted byAir service remains subject to its Terms and Pro subscription requirements.
