# Submitting a value system

Anyone may offer a value system to the collection in [`values/`](values/). You add one folder
and open a pull request. A check tells you within minutes whether the package is well formed,
and a maintainer then reviews it against the collection's policy,
[`POLICY.md`](POLICY.md), and either merges it or says which rule it breaks.

This guide goes through it in seven steps. The policy is the rule. Where this guide and the
policy differ, the policy wins.

## 1. What a package is

A package carries one value system. In this collection it is a folder directly inside
`values/`, named exactly as the package's `name`, with a file named `VALUES.md` at its root.
`VALUES.md` is YAML frontmatter between two `---` lines, then a body in ordinary prose. The
body is the prompt: the text an assistant is given.

The smallest valid file is
[`values/plain-speaking/VALUES.md`](values/plain-speaking/VALUES.md), which is also shown at the
start of [the standard](spec/specification.md):

```markdown
---
name: plain-speaking
description: One person's rules for honest, direct advice.
steward:
  name: Sam Example
  claim: individual
---
Tell me the truth even when it is unwelcome. If I am wrong, say so and say why.
Do not flatter me. Give me your real view before you give me the alternatives.
When you are unsure, tell me you are unsure.
```

That file is one of the standard's own examples. A new package in this collection also needs
two fields that the standard leaves optional (rule C2 of the policy): `version`, a version
such as `1.0.0`, and `license`, one of the six licences the policy accepts. So the frontmatter
of the smallest package you can submit adds two lines:

```yaml
version: 1.0.0
license: CC-BY-4.0
```

Write `version: 1.0.0` with three numbers: `version: 1.0` is read as a number and is refused.

What else to know, with the part of [the standard](spec/specification.md) that says more:

- **The fields** are listed in part 2. `tradition`, `languages` and `tags` are optional, and
  the collection's website uses them to group, filter and search, so give them when they
  apply. `tradition` is broadest first, in your tradition's own terms, such as
  `[Islam, Sunni]`.
- **The body** is at most 7,500 characters. A body longer than 1,500 characters needs a
  section headed `## Core`, the short part that is repeated as a conversation grows. Part 3
  says how the body is read.
- **The folder** may also hold a `.mcp.json` for tools, `skills/` for skills and
  `references/` for bundled texts (part 1), and a `README.md`, which the website links to.
  Step 5 says what tools, skills and texts need here. A README is required only when the
  package declares a server.
- **Nothing else** goes at the top of the folder (rule C6): only `VALUES.md`, `README.md`,
  `LICENSE`, `NOTICE`, `.mcp.json`, `skills/` and `references/`, spelt exactly so. `LICENSE`
  and `NOTICE` hold a licence's text and notices, if your licence asks you to pass them on;
  `LICENSE.md` would be refused. The standard allows files for
  one product, such as Claude Code's `hooks/` or `.claude-plugin/plugin.json`, but this
  collection refuses them, because Claude Code would load them and a hook runs commands.
- **Every file** is UTF-8 text, with no image, archive or other binary file, and the files
  come to no more than 10 MB together (rule C4). The folder holds no symbolic link.

The four packages already in `values/` are the standard's own examples. Read them to see a
folder package: [`example-roman-catholic`](values/example-roman-catholic/) has a skill and
bundled texts, and [`example-islam`](values/example-islam/) declares a server and a model.

## 2. What the policy asks

A package is listed when it is valid and meets the collection rules, says what it is, has its
claim supported, is on the side of the person using it, is written for people to read, does
not direct harm at people, has tools that pass review, may be redistributed, and can be read
by a maintainer. [`POLICY.md`](POLICY.md) says what each of these means. Read it before you
write.

Listing is not endorsing. A value system the maintainers disagree with is listed if it meets
the policy. If you hold that a listed package gets your tradition wrong, the way to say so is
to submit your own.

## 3. How to choose a name

- A name is lower-case letters `a` to `z` and digits, in runs joined by single hyphens, at
  most 64 characters: `my-value-system`, not `My_Value_System`. The folder has exactly that
  name.
- It is not taken: no folder in `values/` has it, and it is not on the policy's list of
  removed names.
- It does not begin `example-` (rule C5).
- It is not the bare name of a tradition, such as `islam` or `christianity`. Say which school,
  community or steward it is: for example the tradition's name with a denomination's name, or
  your own name, after it. Use an institution's name only for a package that institution
  stands behind.
- A translation that you maintain separately is its own package, with the language tag at
  the end of its name, in lower case, such as `-ar` or `-zh-hant`.
- If a package in the collection already names your tradition in `tradition`, use the same
  spelling, so that the website groups the two.
- A listed name never changes, so choose it with care.

## 4. What evidence your claim needs

`steward.claim` says what kind of authority the steward claims. The collection asks for this
before listing:

| Claim | What you need |
|---|---|
| `individual` | Nothing further. The steward's name is not the name of an organization, or of a well-known person other than you. `steward.url` is optional. |
| `organization` | `steward.url` is an address that belongs to the organization, where a page names the package and says the organization stands behind it. |
| `official` | The same public statement, on the address of the body that holds the authority, saying that the package is its official statement. The description says whose official statement it is. Only for a body speaking of its own teaching or rules, never for a whole tradition with no single authority. |

Put the address of the statement in the pull request. A maintainer opens it and reads the
statement before merging.

## 5. Declared servers, skills, texts and models

- **Servers.** A server in `.mcp.json` must be remote: a `url` beginning `https://`. A local
  server, one with a `command`, is refused (rule C3). If the package declares a server, it has
  a `README.md` that says who runs the server and what is sent to it. Before merging, a
  maintainer checks that the server answers and lists its tools, and reads their names and
  descriptions: they must match what the package says the server is for and must not instruct
  the model. The pull request records the date and the tools listed.
- **Skills.** A skill is instructions and texts. It carries no program, does not tell the
  model to run commands, and does not fetch from or send to an address the package does not
  name itself.
- **Bundled texts** in `references/` are in the public domain, or yours to offer, or under
  one of the accepted licences. A text under someone else's copyright is cited and linked, not
  bundled. A text whose status differs from the package's `license` says so in the file itself,
  with its source and the basis of its status, as
  [`apostles-creed.md`](values/example-roman-catholic/references/apostles-creed.md) does.
- **Models.** The standard allows only a model that anyone with access to the provider can
  load. A maintainer loads it once before merging. If no maintainer has access to the
  provider, you are asked to take the model entry out, and the package is listed without it.

## 6. Check it before you submit

The check needs [uv](https://docs.astral.sh/uv/) and a clone of your fork of this repository.
Commit your folder on a branch, then run these from the root of the repository:

```sh
uv sync --project browser --locked
uv run --project browser python -m values_browser check values/
uv run --project browser python -m values_browser build values/ --out "$(mktemp -d)/site"
git diff -z --name-only --no-renames main...HEAD | uv run --project browser python -m values_browser changes
```

- The first installs the program's environment. It is the only one that uses the network.
- `check` runs the standard's own checker on every package first, then the collection rules,
  and prints `accepted` or `refused` for each, with the rules a refused package breaks and,
  under C1, the standard's own failures. Every package must be accepted, yours included.
- `build` makes the collection's website, your package's page included, as a trial. To look
  at the page, give `--out` a directory of your own that does not exist yet, and open
  `values/<name>/index.html` inside it.
- The last line lists what your branch changes since it left `main`, this repository's main
  branch, and checks that it is one folder under `values/` and nothing else. Changes made on
  `main` since then are not counted.

[`browser/README.md`](browser/README.md) says what each command prints and how each rule is
read.

## 7. After you open the pull request

1. The pull request template gives you a checklist: the name, the kind of claim and where the
   steward's statement is, the licence and your statement of rights, who runs any declared
   server, and the source of any bundled text. Fill it in.
2. The check runs on the pull request: the standard's own checks, the one-folder rule, the
   collection rules, and a trial build of the website and of the marketplace file. It has no
   write access to the repository, uses no secret and publishes nothing.
3. A maintainer reviews the package against the policy, with your checklist. They may ask for
   changes. If they decline it, they say which rule it breaks, and you may revise it and
   submit again.
4. After the merge, nothing more is asked of you. The website and the Claude Code marketplace
   file are rebuilt from `values/` automatically. Your package's page is
   `https://faithfamilytechnologynetwork.github.io/values.md/values/<name>/`, and it installs in
   Claude Code with `/plugin marketplace add faithfamilytechnologynetwork/values.md` and then
   `/plugin install <name>@values-md`.
5. A later change to the package is a new pull request, reviewed like a new package. It comes
   from the steward or with the steward's agreement, and it carries a new `version`.
