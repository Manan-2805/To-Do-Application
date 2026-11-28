#!/usr/bin/env bash
set -euo pipefail

bucket=todosphere-attachments
awslocal s3api head-bucket --bucket "$bucket" >/dev/null 2>&1 ||
  awslocal s3 mb "s3://$bucket" --region us-east-1
