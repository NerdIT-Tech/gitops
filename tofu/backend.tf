# State lives in an S3 bucket created by hand (see docs/bootstrap.md).
# AWS credentials come from AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY in the Secrets file.
#
# State encryption is configured through the TF_ENCRYPTION environment variable
# (also in the Secrets file), because OpenTofu does not allow variables in an
# encryption block and the passphrase must not be committed.
terraform {
  backend "s3" {
    bucket       = "nerdit-tech-terraform-state"
    key          = "homelab/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
