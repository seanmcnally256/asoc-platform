# asoc-platform

Application code for the **agentic SOC lab**, built into container images that [asoc-cluster](https://github.com/seanmcnally256/asoc-cluster) deploys by digest.

> **MCP servers are the newest thing attackers probe. This lab puts one on the internet and lets an AI SOC learn to defend it.**

## What lives here

| Component | Phase | Does |
|---|---|---|
| `honeypot/` | 4 | Public MCP server posing as a fictional company's HR system, with fake data; writes logs and nothing else |
| `rule-runner/` | 6 | Runs the rules from asoc-detections against new events and writes alerts |
| `slack-bridge/` | 5 | The only component that talks to Slack: posts findings, records the human's decision |

Each component arrives with its tests and its image build. The ClickHouse schema lives in asoc-cluster, next to the database, and is applied by a Job there.

## Repositories

| Repo | Holds |
|---|---|
| [asoc-infra](https://github.com/seanmcnally256/asoc-infra) | AWS infrastructure and its CI/CD |
| [asoc-cluster](https://github.com/seanmcnally256/asoc-cluster) | Everything Flux applies to the cluster, including the ClickHouse schema |
| [asoc-detections](https://github.com/seanmcnally256/asoc-detections) | Detection rules as code, with tests |
| **asoc-platform** (this one) | Application code and container images |

## Checks

Every PR runs a secret scan over the full history (with a self-test) and lint (actionlint, yamllint, shellcheck). `main` accepts changes only through pull requests with passing checks.

## License

[MIT](LICENSE)
