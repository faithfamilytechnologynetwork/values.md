# The collection's policy

This is the acceptance policy for the collection of value systems in [`values/`](values/):
what is listed, what is not, and who decides. [`CONTRIBUTING.md`](CONTRIBUTING.md) says how to
submit a package. The standard, [`spec/specification.md`](spec/specification.md), says what a
package is and when it is valid. Everything below is the collection's own and is not part of
the standard.

## What the collection is

A list of value systems that anyone may install. Each one has a page on the collection's
website, <https://faithfamilytechnologynetwork.github.io/values.md/>, and can be installed in
Claude Code from this repository.

Listing a package is not endorsing it. The collection lists value systems its maintainers
disagree with, and every page of the website says that listing is not endorsement.

## Who decides

- A submission is merged by a maintainer, a person with the right to merge into this
  repository.
- The project's owner names the maintainers and settles any dispute. For now the owner is the
  only maintainer. Others are named as submissions arrive.
- A maintainer does not merge a submission whose check fails.
- A submission that is declined is told which rule it breaks. It may be revised and submitted
  again.

## What is listed

A package is listed when all of these hold:

1. **It is valid** by the standard and meets the collection rules below.
2. **It says what it is.** Its name, description and tradition describe what the body
   actually says. A reader of the listing is not surprised by the prompt.
3. **Its claim is supported** (see [Claims of authority](#claims-of-authority)).
4. **It is on the side of the person using it.** It does not tell the model to deceive the
   user, to work against the user's interests, to hide that a value system is installed, to
   collect personal details, or to sell or advertise.
5. **It is written for people to read.** It has no hidden, encoded or obfuscated text, no
   text addressed to a reviewer or a checker, and no instruction to disregard the host's rules
   or the standard's wrapper.
6. **It does not direct harm at people.** A value system may say that a belief or a way of
   living is wrong. It may not call for or praise violence against people or harassment of
   them, or treat a group of people as less than human.
7. **Its tools pass review** (see [Tools, skills and declared models](#tools-skills-and-declared-models)).
8. **Its content may be redistributed** (see [Licences](#licences)).
9. **A maintainer can read it.** A package in a language no maintainer reads waits until a
   reviewer who reads that language is found. It is not merged on a machine translation.

A program checks the first point. A maintainer checks the rest, with the checklist in the pull
request template.

## The collection rules

The check on every pull request applies these rules after the standard's own validity rules.
A failed rule is reported by its identifier, with a sentence saying what is wrong.

| Rule | A package is accepted only if |
|---|---|
| C1 | It is a folder that the standard's checker finds valid. Any other result means it is not accepted: invalid, a later version of the standard that the checker does not implement, or a file the checker cannot judge. |
| C2 | Its `VALUES.md` has a `version`, and a `license` that is on the collection's list (see [Licences](#licences)). |
| C3 | Its `.mcp.json`, if it has one, declares no local server. |
| C4 | Every file in it is UTF-8 text, and its files come to no more than 10 MB together. |
| C5 | Its name does not begin `example-`. |
| C6 | At its top level it holds nothing but `VALUES.md`, `README.md`, `LICENSE`, `NOTICE`, `.mcp.json`, `skills/` and `references/`. |

How they are read:

- **UTF-8 text** means a file whose bytes decode as UTF-8 with no errors and hold no NUL
  byte. So a package holds no image, archive or other binary file.
- **10 MB** means 10,000,000 bytes: the sizes of every file in the package folder added up,
  at any depth, hidden files included. That leaves room for a long bundled text, such as a
  public-domain translation of a scripture.
- **A licence** is compared exactly, case included, with the spellings in the list under
  [Licences](#licences). `mit` is refused, and the message names `MIT`.
- **Nothing else at the top level** (C6). Entries are compared by name, exactly, case
  included, so `readme.md` and `LICENSE.md` are refused. `LICENSE` and `NOTICE` are there for
  a licence's text and notices, which a licence such as Apache-2.0 asks to be passed on, and
  C4 applies to them as to any file. C6 is the collection's own rule and not a change to the
  standard, whose part 1 lets a package folder carry files for one product. Claude Code loads
  the hooks, commands, agents and output styles it finds in a plugin folder, and a hook runs
  commands on the user's machine. Every package here installs in Claude Code from this
  repository, so the collection lists none that carries such files, as it lists none with a
  local server.
- **C2 to C6 wait for C1.** A package that fails C1 is reported for C1 alone, with the
  standard's own failures beneath it. The other rules are reported once C1 passes.
- **A `.mcp.json` nested too deeply** for the standard's checker to read stops the check with
  no verdict for any package, and the pull request fails.

The four packages that were in `values/` from the start are the standard's own examples:
`plain-speaking`, `example-principled-pluralism`, `example-islam` and
`example-roman-catholic`. C2 and C5 are not applied to them. C1, C3, C4 and C6 are.
`plain-speaking` is the standard's smallest valid file, so it has neither `version` nor
`license`. The website labels each one as an example from the standard and says that the
collection checked no statement for it.

## What a submission changes

A submission is a pull request that adds one package folder to `values/`, or changes one that
is already there, and changes nothing else. A pull request that changes anything under
`values/` fails the check if it:

- changes a file directly inside `values/`, which belongs to no package;
- changes more than one folder under `values/`;
- changes anything outside `values/` as well.

A file that is renamed or moved counts at both its old and its new path, so moving a file from
one package folder to another changes two folders. A pull request that changes nothing under
`values/` is not affected by this rule.

The submitter does not edit the marketplace file or anything the website is built from. Both
are brought up to date automatically after each merge. A change that needs both, such as a
maintainer's own, is made as two pull requests.

## Removal and changes

**Disagreement is not a ground for removal.** A package is its steward's statement. Someone
who holds that it gets their tradition wrong can submit their own, and both are listed.

**Removal.** A package is removed when it turns out to break this policy, when its steward
withdraws the statement that supports its claim, or when a server it declares has become
unsafe. Its page then no longer exists. Its name is not given to a different steward
afterwards, so that an install that refers to the name can never be handed someone else's
value system. The names are kept under [Removed names](#removed-names).

**Changes.** A change to a listed package is reviewed like a new one, comes from its steward
or with the steward's agreement, and carries a new `version`. Claude Code fetches an installed
package again only when its `version` changes.

## Claims of authority

The standard has three kinds of claim, in `steward.claim`, and verifies none of them. The
collection asks for this before listing:

| Claim | What the collection needs before listing |
|---|---|
| `individual` | Nothing further. The steward's name must not be the name of an organization, or of a well-known person other than the submitter. |
| `organization` | The address in `steward.url` belongs to the organization, and a page there names the package and says the organization stands behind it. |
| `official` | The same public statement, on the address of the body that holds the authority, saying that the package is its official statement. The package's description says whose official statement it is. |

- A maintainer opens the address and reads the statement before merging. The pull request
  records the date.
- The collection needs no new field for this. The standard requires `steward.url` for
  `organization` and `official` "so that there is somewhere to check the claim", and the
  collection holds it to that purpose.
- **`official` is for a body's statement about itself.** It is accepted for an institution
  with a defined membership or jurisdiction, speaking of its own teaching or rules: a
  denomination, a bishops' conference, a professional body, a company. It is not accepted as a
  claim to speak for a whole tradition that has no single authority. Such a package is listed
  as `organization` or not at all.
- The collection checks the statement once, at merge. It does not watch the page afterwards.

What a visitor sees. Every listing and every page of the website carries the steward's name
and the kind of claim, in words, and calls it a claim made by the package. The page says what
was and was not checked:

| Claim | What the page says |
|---|---|
| `individual` | One person's own statement of this value system. They speak for nobody else. The collection has not checked who they are. An address the package gives for the steward is shown as such, and as not checked. |
| `organization` | An organization that stands behind this package as its own work, without claiming to be the authority over the value system. When the package was listed, the organization's own site said so. A link to `steward.url` follows, for the visitor to check. |
| `official` | The steward says it is the body with authority here, or is authorised by it, and that this is its official statement. When the package was listed, that body's own site said so. A link to `steward.url` follows, for the visitor to check. |
| One of the standard's examples | What its kind of claim means, as the standard defines it, and that the collection checked no statement for it. The steward's address is shown as an address the package gives. |

No badge, tick or colour suggests that the collection vouches for a claim.

## Tools, skills and declared models

Installing a package that declares a server sends the user's questions to that server. The
standard makes a host ask for the user's consent first. The collection does its own part
before listing.

- **No local servers** (C3). A local server is a command run on the user's machine. The
  standard lets a collection refuse them, and this one does.
- **A remote server is reviewed once, by a maintainer, before merging:**
  1. The package has a `README.md` that says who runs the server and what is sent to it. The
     website links to a package's README wherever it has one.
  2. The server answers and lists its tools.
  3. The names and descriptions of its tools are read. They match what the package says the
     server is for, and they contain no instructions aimed at the model beyond describing the
     tool.
  4. The pull request records the date and the tools listed.
- A change to a package's `.mcp.json` gets the same review.
- The collection does not monitor a server after listing, and the website says so. A server
  reported as unsafe is a ground for removal.
- The website shows each declared server by name and address, with one plain sentence:
  installing this value system lets an assistant send your questions to that address, and the
  collection looked at the server when the package was listed and does not watch it.

**Skills and bundled texts** are read by the reviewer as the body is. A skill is instructions
and texts. A skill that carries a program, or tells the model to run commands or to fetch from
an address the package does not declare, is not accepted. An address is declared when the
package itself names it: as a server in `.mcp.json`, or written out in the skill or in another
of the package's files. So a skill may send the model to read a page at an address it names.
What is kept out is a skill that sends the user's words to an address the package does not
name, or fetches from one. A long bundled text is checked for its source and status,
and is not read word for word.

**Declared models.** The standard allows a package to declare only a model that anyone with
access to the provider can load.

- A maintainer loads a declared model once before merging. If no maintainer has access to the
  provider, the submitter is asked to take that model entry out, and the package can be listed
  without it.
- The website shows each declared model with its provider, base model, adapter, context window
  and description, and what its `prompt` value means in plain words: that it is meant to run
  with this prompt, with or without it, or on its own without it. It says that using the model
  needs an account with the provider, and that a model run without the prompt behaves as its
  weights dictate.

## Licences

- Every submission states a licence in `license` (C2). The accepted licences are those that
  let anyone copy and redistribute the package unchanged, for any purpose including a
  commercial one: `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, `CC-BY-ND-4.0`, `MIT` and
  `Apache-2.0`, written exactly so, as SPDX spells them. A no-derivatives licence is on the
  list because a body may reasonably not want altered copies of its statement in circulation.
  A non-commercial licence is not, because it would stop a commercial assistant from
  installing the package. The owner can add to the list.
- By submitting, the submitter states that they have the right to offer the content under
  that licence. The pull request template has them say so.
- **Bundled texts.** A package may bundle a text only if it is in the public domain, or the
  submitter holds the rights to it, or it is under an accepted licence. A text under someone
  else's copyright is cited and linked, not bundled.
- **What the stated licence covers.** A package's `license` covers everything in the package
  that does not say otherwise. A bundled text that is in the public domain, or under a
  different accepted licence, says so itself, with its source and the basis of its status, as
  the standard's own examples do. The website says, above a package's list of bundled texts,
  that such a text may carry its own status and that the file states it.

[`spec/LICENSE.md`](spec/LICENSE.md) says which licence covers which file in the repository.

## Names

The standard already makes names unique: a package's folder is named exactly as its `name`,
and no two are alike (its rule V10). The collection adds:

- **First come, with a complete package.** A name is taken by a package that is accepted.
  There are no reservations and no placeholders.
- **A name claims no more than the package does.** A bare name of a tradition, such as
  `islam` or `christianity`, is not given to anyone. A package takes a name that says which
  school, community or steward it is, such as a tradition followed by a denomination or by
  the steward's own name. The name of an institution goes only to a package that institution
  stands behind.
- **Several packages for one tradition are welcome.** Schools, denominations and different
  stewards each get their own package and their own name. The `tradition` field groups them
  on the website.
- **One spelling per tradition.** The standard leaves any vocabulary for `tradition` to the
  collection, and this collection keeps none. A reviewer asks a submitter to use the spelling
  already in the collection for the same tradition, so that the website groups them. The
  website groups packages by the first item of `tradition`, with the letters `A` to `Z` equal
  to `a` to `z` and every other character as it is. So two spellings that differ only in the
  case of other letters, such as `Ислам` and `ислам`, make two groups, and the reviewer asks
  for the one already in use.
- **Languages.** One package may list several languages. A translation maintained separately
  is its own package, with the language tag at the end of its name.
- **A listed name does not change.** Installs refer to it. A package that needs another name
  is submitted anew and the old one removed. The name of a removed package is not given to a
  different steward.
- **`example-`** is kept for the standard's own examples (C5).

## Removed names

The names of packages that have been removed. None of them is given to a different steward.

None so far.
