# AWS S3 and IAM setup (Person 1)

One private S3 bucket and one IAM user that can touch that bucket and nothing else.

## 1. One command (recommended)

Needs an AWS account and admin-level credentials on your own machine (`aws configure`, or the
`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` of an admin user). Bucket names are global, so add digits.

```bash
pip install boto3
python deploy/aws/setup_aws.py --bucket cloud-ids-yourname-4821 --region ap-south-1
```

It prints the new IAM user's access key **once**. Save it right away.

What gets created:

| Item | Setting |
|---|---|
| Bucket | private, all public access blocked, versioning on, SSE-S3 encryption |
| Folders | `data/raw/`, `data/processed/`, `models/`, `prediction-logs/` |
| Lifecycle | `prediction-logs/` expire after 90 days, to stay inside the free tier |
| IAM user | `cloud-ids-app`, no console password |
| IAM policy | [iam_policy.json](iam_policy.json): list, get and put objects in this one bucket. No delete, no other bucket, no other service |

The script is safe to run again. `--rotate-key` replaces the access key, `--no-key` skips key creation.

## 2. Same thing in the AWS console

1. S3, Create bucket: name, region `ap-south-1`, keep "Block all public access" on, enable Bucket
   Versioning and default encryption (SSE-S3). Create folders `data/raw`, `data/processed`, `models`, `prediction-logs`.
2. IAM, Users, Create user `cloud-ids-app` (no console access), Add permissions, Create inline policy,
   JSON tab, paste [iam_policy.json](iam_policy.json) with `BUCKET_NAME` replaced by your bucket name.
3. Security credentials, Create access key, "Application running outside AWS".

## 3. Where the keys go

Never commit keys. `.env`, `*.pem` and `*.key` are git-ignored.

| Place | Names |
|---|---|
| Local `.env` (next to `docker-compose.yml`) | `S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` |
| GitHub, Settings, Secrets and variables, Actions (Person 4) | the same four names |
| Oracle VM `.env` (Person 4) | the same four names |

`docker-compose.yml` already forwards these four variables into the API containers.

## 4. Check it works

```bash
export S3_BUCKET=cloud-ids-yourname-4821 AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... AWS_DEFAULT_REGION=ap-south-1
python data/s3_utils.py ping            # OK: can read and write s3://...
python data/preprocess.py --upload      # or: python data/s3_utils.py push-data
python data/s3_utils.py list data/
# after the API has served a request:
python data/s3_utils.py logs --tail 10  # newest predictions, proves logging works
curl http://localhost/status            # "s3_logging": true
```

PowerShell: `$env:S3_BUCKET = "..."` instead of `export`.

## Security notes for the report

* Least privilege: the key can only read and write objects in one bucket. If it leaks, an attacker cannot
  delete data (versioning also keeps old copies), touch other buckets, or use other AWS services.
* No keys in code, images or git: they are injected as environment variables and GitHub Secrets.
* Data is private and encrypted at rest. Traffic to S3 uses HTTPS (boto3 default).
