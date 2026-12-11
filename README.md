# issue-tester

Prototype from the semestral project *Automated testing of web applications based on GitHub Issues*
(Business Informatics, FIT CTU). The system reads a bug issue, generates a Playwright E2E test, runs it
on every affected version and on the fixed version, and reports the result in the issue. A person
makes every final decision: new tests reach the test suite only through a reviewed pull request.

> Status: work in progress. Implemented so far: run record, decision rules, GitHub and LLM gateways,
> configuration, run store. Not yet: issue analyst, test generation, test runner, reporter, bug fix scenario.

## Repositories

| Repository | Role | What the system does there |
|---|---|---|
| [`Ronikras/demo-shop`](https://github.com/Ronikras/demo-shop) | application under test; versions are branches; bug issues | reads issues, posts comments, sets labels |
| [`Ronikras/demo-shop-tests`](https://github.com/Ronikras/demo-shop-tests) | test suite | opens pull requests with new tests |
| `Ronikras/issue-tester` (this one) | source code of the system | nothing |

## Usage

```bash
npm ci
cp .env.example .env    # fill in the two GitHub tokens and the OpenRouter key
npm start -- --issue 12 --fixed 1.2                     # normal mode
npm start -- --issue 12 --fixed 1.2 --mode evaluation   # evaluation mode: writes nothing to GitHub
```

`--fixed` names the fixed version; without it `defaultFixedVersion` from the configuration is used.

## Configuration

`issue-tester.config.json` holds the repositories, the version-to-branch map, the model and the
limits per issue. It contains no secrets; tokens and the model key come from environment variables
(see `.env.example`). The limits and the model stay fixed for the whole evaluation.

## Project structure

```
src/
  cli.ts                     entry point, one issue per run (FR1)
  config/                    configuration file and secrets from the environment
  domain/run-record.ts       data model of the run record (thesis Figure 4)
  evaluator/                 decision rules of Table 7 and the rerun policy (FR7, FR8)
  gateways/github/           GitHub gateway: interface, Octokit with allow-list, dry-run, mock (NFR1, NFR4)
  gateways/llm/              LLM gateway: interface, OpenRouter, mock, cost ledger (NFR2, NFR6, NFR7)
  scenario/                  base class of scenarios (Strategy + Template Method)
  store/                     one JSON file per run, secrets redacted (NFR2, NFR3)
  testing/                   builders for unit tests, not part of the build
```

## Design patterns

| Pattern | Where | Why |
|---|---|---|
| Adapter | `OctokitGitHubGateway`, `OpenRouterLlmGateway` | external APIs behind the system's own interfaces |
| Dependency injection | `ScenarioContext` | real or mock gateways chosen at start, scenario code unchanged (NFR4) |
| Strategy | `ScenarioStrategy` subclasses | one strategy per scenario; UC2 and UC3 are added without changing UC1 |
| Template Method | `ScenarioStrategy.run()` | fixed skeleton of every run: record, limits, saving |
| Decorator | `DryRunGitHubGateway`, `MeteredLlmGateway` | evaluation mode without writes; token and cost accounting on every call |

## Development

```bash
npm run check   # type check + lint + unit tests, the same as CI
```

ESLint enforces cyclomatic complexity ≤ 10, function length ≤ 50 lines and file length ≤ 500 lines.
Unit tests use the mock gateways and make no network calls (NFR4).

## Security

- Two fine-grained tokens, one per repository; no token can change the product code.
- Every GitHub request is checked against an allow-list of routes and repositories before it is sent,
  so the system cannot close an issue or merge a pull request even through a programming error.
- The `main` branch of the test repository is protected and needs an approving review.
- Tokens and keys are never written to the repository, the run record or comments.
