# Part 9: Deployment (Chapters 24-26)

| File | What it does |
|---|---|
| `ch24_01_preflight.py` | checks an environment's settings before a release |
| `env/*.env.example` | the settings for development, staging, production |
| `azure/platform.bicep` | database, Key Vault, identity (run once) |
| `azure/jobs.bicep`, `app.bicep`, `settings.bicep` | jobs and the API |
| `azure/bootstrap.sh` | one-time setup per environment |
| `azure/deploy.sh`, `release.sh` | used by the pipeline |
| `ch26_01_smoke.py` | checks a deployed service |

Pipelines: `.github/workflows/deploy.yml` and `rollback.yml`. Nothing
deploys until the repository variable `DEPLOY_ENABLED` is `true`.

These templates compile and the pipeline files pass `actionlint`, but they
have not been run against a real Azure subscription. Try staging first.
The database firewall rule is for learning: use private networking before
storing real customer data. Azure resources cost money; delete the
resource groups when you finish practising.
