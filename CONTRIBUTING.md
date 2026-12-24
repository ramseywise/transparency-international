# Contributing

## What this project is

Research tools for studying business and fossil fuel presence in national delegations to
the UN climate talks. The [README](README.md) describes the steps and the folders.

Every count in this repository is provisional. The labels are not yet validated by people
and the report is not approved.

## Three kinds of contribution

They are handled differently, so say which one yours is.

| Kind | Examples | Who decides |
|---|---|---|
| **Tools** | A bug in `src/`, a faster look-up, a missing test, a clearer document | The maintainer, by code review |
| **Method** | A question about a definition, a threshold, the sampling or the statistics | The lead researcher. Open a "Method question" issue; do not change the codebook in a pull request |
| **A classification** | "This organisation is labelled wrongly", with a source | The lead researcher. Open a "Classification" issue with the evidence |

A pull request does not change the codebook, a definition, a threshold or a report number
unless the decision is already recorded in `docs/unfccc-delegates/decisions.md` with a
version, a name and a date. Naming an organisation as fossil-linked always needs that
approval first.

## Run it locally

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

```bash
make setup     # install, and the checks that run before each commit
make check     # lint, then every test: what GitHub runs on a pull request
make evals     # how often the tools are right; nothing is paid for
```

The processed data (`data/processed/`) is not in the repository, so the report cannot be
rebuilt from a fresh copy. The tests do not need it.

## Propose a change to the tools

1. Open an issue first.
2. Branch from `main`. Keep the change to one topic.
3. A change to a shared tool comes with a test.
4. Run `make check`. Run `make evals` if you changed a look-up, a rule or a search tool.
5. Open a pull request and fill in the template.

## What must not be in a pull request

- Anything from `data/processed/`, `data/literature/` or `notebooks/`.
- A list of people, in the code, the documents or the description.
- A key, a password or a `.env` file.

## Writing

Use plain language. Many readers are researchers and not engineers, and many read English
as a second language. Explain a technical term the first time you use it.

## Licence

Code contributions are accepted under [MIT](LICENSE). Documents and data are under
[CC BY 4.0](LICENSE-DATA.md), which also lists what is not covered.

## Conduct

This project follows the [Contributor Covenant, version 2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/)
in issues, pull requests and discussions. Be respectful, disagree with ideas and not with
people, and do not publish anyone's private information.

To report someone's behaviour, contact the maintainer
([@ramseywise](https://github.com/ramseywise)) privately, using the contact details on
that GitHub profile. Do not open a public issue for a conduct report. Reports are kept
confidential.

## Security

See [SECURITY.md](SECURITY.md).
