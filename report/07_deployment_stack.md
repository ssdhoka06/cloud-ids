# 7 Deployment stack and architecture (Person 4 part)

```
GitHub push -> GitHub Actions: test -> build ARM64 image -> GHCR
                                              |
                                  SSH deploy to Oracle Cloud VM (Ubuntu, Ampere A1)
                                              |
                       Nginx :80 -> API container x2 (FastAPI + CNN-LSTM) -> S3 prediction logs
                                              |
                                  Prometheus :9090 -> Grafana :3000
```

**IaaS (Oracle Cloud Free Tier).** A VM.Standard.A1.Flex instance (ARM Ampere, 2 OCPU, 12 GB) runs Ubuntu with Docker. Only ports 22 (SSH) and 80 (HTTP) are opened, in both the Oracle security list and the VM firewall.

**CI/CD (GitHub Actions).** `.github/workflows/deploy.yml` has three jobs. `test` runs pytest on every push and pull request. `build-and-push` builds a linux/arm64 image with Docker Buildx and pushes it to GitHub Container Registry, tagged `latest` and with the commit SHA. `deploy` copies the compose files to the VM over SSH, logs in to GHCR, pulls the image, fetches the newest model from S3, runs `docker compose up -d` and smoke-tests `/api/health`. A concurrency group serialises deployments.

**Secrets.** The SSH key, VM address and AWS keys are GitHub Secrets. The pipeline writes them into a mode-600 `.env` on the VM; no key is committed.

**Why this design.** Building in CI and pulling on the VM keeps build load off the small free-tier machine, commit-SHA tags give traceable versions and easy rollback, and the ARM build matches the Ampere VM.
