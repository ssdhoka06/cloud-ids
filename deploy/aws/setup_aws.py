"""Create the S3 bucket and the IAM user for the cloud IDS. Owner: Person 1.

Run once, with credentials that are allowed to create buckets and IAM users
(your own AWS account, set up with `aws configure` or AWS_* environment variables):

  python deploy/aws/setup_aws.py --bucket cloud-ids-<your-name>-<random digits> --region ap-south-1

What it does (safe to run again, it skips what already exists):
  1. Creates a private bucket with versioning, default encryption and all public access blocked.
  2. Creates the folder markers data/raw/, data/processed/, models/ and prediction-logs/.
  3. Adds a lifecycle rule that deletes prediction logs after 90 days (keeps free tier usage low).
  4. Creates an IAM user (default: cloud-ids-app) with ONE inline policy, deploy/aws/iam_policy.json:
     list, read and write objects in this bucket, nothing else. No delete, no other bucket,
     no other AWS service.
  5. Creates an access key for that user and prints it ONCE. Copy it straight into GitHub
     Secrets and your local .env. It is never written to disk by this script.

Use --no-key to skip step 5, and --rotate-key to replace the user's existing keys.
"""
import argparse
import json
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

POLICY_FILE = Path(__file__).with_name("iam_policy.json")
FOLDERS = ["data/raw/", "data/processed/", "models/", "prediction-logs/"]


def create_bucket(s3, bucket: str, region: str) -> None:
    try:
        if region == "us-east-1":
            s3.create_bucket(Bucket=bucket)
        else:
            s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": region})
        print(f"Created bucket {bucket} in {region}")
    except ClientError as e:
        if e.response["Error"]["Code"] in ("BucketAlreadyOwnedByYou",):
            print(f"Bucket {bucket} already exists, reusing it")
        else:
            raise

    s3.put_public_access_block(
        Bucket=bucket,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True, "IgnorePublicAcls": True,
            "BlockPublicPolicy": True, "RestrictPublicBuckets": True,
        },
    )
    s3.put_bucket_versioning(Bucket=bucket, VersioningConfiguration={"Status": "Enabled"})
    s3.put_bucket_encryption(
        Bucket=bucket,
        ServerSideEncryptionConfiguration={
            "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]
        },
    )
    s3.put_bucket_lifecycle_configuration(
        Bucket=bucket,
        LifecycleConfiguration={"Rules": [{
            "ID": "expire-prediction-logs-90-days",
            "Status": "Enabled",
            "Filter": {"Prefix": "prediction-logs/"},
            "Expiration": {"Days": 90},
            "NoncurrentVersionExpiration": {"NoncurrentDays": 7},
            "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 2},
        }]},
    )
    for folder in FOLDERS:
        s3.put_object(Bucket=bucket, Key=folder, Body=b"")
    print("Configured: private, versioned, encrypted, folders created, 90 day log expiry")


def create_user(iam, user: str, bucket: str, make_key: bool, rotate: bool) -> None:
    try:
        iam.create_user(UserName=user)
        print(f"Created IAM user {user}")
    except ClientError as e:
        if e.response["Error"]["Code"] != "EntityAlreadyExists":
            raise
        print(f"IAM user {user} already exists, updating its policy")

    policy = POLICY_FILE.read_text().replace("BUCKET_NAME", bucket)
    iam.put_user_policy(UserName=user, PolicyName="cloud-ids-s3-single-bucket", PolicyDocument=policy)
    print(f"Attached policy limited to arn:aws:s3:::{bucket}")

    if not make_key:
        return
    existing = iam.list_access_keys(UserName=user)["AccessKeyMetadata"]
    if existing and not rotate:
        print("User already has an access key. Re-run with --rotate-key to replace it.")
        return
    for k in existing:
        iam.delete_access_key(UserName=user, AccessKeyId=k["AccessKeyId"])
    key = iam.create_access_key(UserName=user)["AccessKey"]
    print("\n=== SAVE THESE NOW. The secret cannot be shown again. ===")
    print(f"AWS_ACCESS_KEY_ID={key['AccessKeyId']}")
    print(f"AWS_SECRET_ACCESS_KEY={key['SecretAccessKey']}")
    print(f"S3_BUCKET={bucket}")
    print("==========================================================")
    print("Put them in GitHub Secrets and a local .env file (.env is git-ignored). Never commit them.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bucket", required=True, help="globally unique bucket name")
    ap.add_argument("--region", default="ap-south-1")
    ap.add_argument("--user", default="cloud-ids-app")
    ap.add_argument("--no-key", action="store_true")
    ap.add_argument("--rotate-key", action="store_true")
    args = ap.parse_args()

    session = boto3.session.Session(region_name=args.region)
    create_bucket(session.client("s3"), args.bucket, args.region)
    create_user(session.client("iam"), args.user, args.bucket, not args.no_key, args.rotate_key)
    print(f"\nNext: export S3_BUCKET={args.bucket} AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... "
          f"and run `python data/s3_utils.py ping`")


if __name__ == "__main__":
    main()
