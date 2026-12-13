# The answers

Each key the templates use, what it is for, and an example. The examples come from Sonde,
a C++/Qt library the workflow was extracted from. Write the answers as a JSON object.
Values are inserted as they are, so Markdown in them is kept.

Infer what you can from the repository (README, build files, CI, existing docs, git
remote and branches) and propose it; ask only for what you can't infer.

| Key | What | Example |
|---|---|---|
| `project_name` | The project's name, as written in prose | `Sonde` |
| `project_summary` | One or two sentences: what it is, for whom | `Sonde is an MCP server that a Qt 6.8+ application embeds, so an AI agent can look inside it and drive it.` |
| `default_branch` | The protected branch | `master` |
| `layout_rows` | Rows of the "Where things are" table, one per line, `\| path \| what \|`. The template adds the rows for docs/ and tools/ | `` \| `src/core/` \| The server, protocol and events \| `` |
| `build_commands` | The commands to configure, build and test, one per line, in a bash block | `cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Debug`<br>`cmake --build build`<br>`ctest --test-dir build -j8` |
| `setup` | What to install before building, in a sentence or a list | `Install Qt 6.8 or later and mise; mise install pins the rest.` |
| `design_triggers` | What else needs a design document, after "the architecture" | `the public API, the tools or the sonde command, threads or processes` |
| `prior_art` | Where to look before inventing, as a phrase | `the current MCP specification revision, its official extensions, and SEPs that are accepted, final or in progress` |
| `stability_rule` | The compatibility promise and what it covers, in plain text: the template makes it bold | `1.x stays source compatible: add and deprecate, never rename or remove, in the C++ API, the tools and their arguments, and the command's options.` |
| `run_it` | How to check a change in the running product, as a phrase | `run an example and drive it with build/sonde or the MCP tools` |
| `rough_edges` | `true` to keep a log of rough edges found using the product on itself (dogfooding); only for a product that can be used in its own development | `true` |
| `dogfood` | With `rough_edges`: how the project uses itself, in a sentence | `Check a change in a running example with build/sonde, and reproduce an example's CI failure through Sonde.` |
| `ci_note` | What to know about CI, as a sentence; empty if nothing | `macOS runners are scarce: push in batches, not each commit.` |
| `writing_style` | The style of the documentation | `The guides are plain English (British spelling: behaviour, licence), in short sentences, for a reader who doesn't know the code.` |
| `licence` | The licence, as it reads after "is under the" | `MIT licence` |
| `review_extra_checks` | A list of checks a reviewer runs for some changes, with when | `- for parsing or lifetimes: the sanitizers (\`cmake --preset asan\`)` |
| `release_steps` | Steps of the project's own, added after the generic release steps; empty if none | `6. Update the version in the plugin manifest.` |
| `today` | Filled in when left out | `2026-12-13` |

## Profiles

`--profile` picks the starting `tools/checks.toml`: `cpp-cmake`, `python`, `rust`, `go`,
`node`, or `generic` (no steps, every field explained). Edit the result to the
project's real commands: the profile is a start, not the answer. Check that every
command it names exists in the project (a `test` script in package.json, a
`run-clang-tidy` on the path) before saying the setup is done.
