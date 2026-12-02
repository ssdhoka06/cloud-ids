# Oracle Cloud VM and CI/CD (Person 4)

Every push to `main` runs `.github/workflows/deploy.yml`: test -> build ARM64 Docker image -> push to GHCR -> SSH to the VM -> `docker compose up -d` -> smoke test `http://<VM>/api/health`.

## 1. Create the VM (Oracle Cloud Free Tier)

1. Compute -> Instances -> Create. Image: Ubuntu 22.04 or 24.04. Shape: **VM.Standard.A1.Flex** (Ampere ARM), 2 OCPU / 12 GB is enough.
2. Upload or generate an SSH key pair. Keep the private key (`.pem`) out of git.
3. Networking -> your VCN -> Security List -> add **ingress rules** for TCP **22** and **80** from `0.0.0.0/0`.
4. SSH in and run `bash deploy/oracle/setup_vm.sh` (installs Docker + compose, opens port 80 in the OS firewall, creates `~/cloud-ids`). Log out and back in.

## 2. GitHub Secrets (Settings -> Secrets and variables -> Actions)

| Secret | Value |
|---|---|
| `ORACLE_HOST` | public IP of the VM |
| `ORACLE_USER` | `ubuntu` |
| `ORACLE_SSH_KEY` | full contents of the private key |
| `S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` | from Person 1's IAM user (`deploy/aws/README.md`) |

`GITHUB_TOKEN` is provided automatically. Also create a GitHub **Environment** named `production`. Nothing secret is committed; the pipeline writes a mode-600 `.env` on the VM.

## 3. Demo

Public URL: `http://<ORACLE_HOST>/`. Push any change to `main`, watch the Actions run, then refresh. Roll back by re-running an older workflow run (images are also tagged with the commit SHA).

## Model files

The deploy step downloads `models/cnn_lstm/latest` from S3 into `~/cloud-ids/saved_models`. Person 2 must upload it first:
`python data/s3_utils.py push-model cnn_lstm saved_models/cnn_lstm.keras`.
