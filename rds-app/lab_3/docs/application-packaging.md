# Application packaging and regional Golden AMIs

Health Chart source and browser assets are baked into the regional Golden AMI. EC2 user data only verifies the expected release, configures the environment/systemd service, and starts the app and CloudWatch agent. App growth no longer consumes [EC2's 16 KiB user-data budget](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html). No artifact bucket, download permission, or additional runtime network path is introduced.

## Build a release

1. Finish and test the `app/` changes in the checkout that will be used for Terraform.
2. Launch a clean Amazon Linux 2023 builder with the package-download access required by the existing Golden AMI workflow. Do not use a running chart instance as a builder. The script refuses an existing `/opt/health-chart` directory.
3. Copy this checkout's `app/` directory and the [Golden image script](../terraform/modules/compute/templates/health-chart-golden-image.sh.tpl) to the builder using your approved transfer method. Do not copy `.env`, database files, AWS credentials, Terraform state, or local variable files. The runtime allowlist also excludes those file types.
4. On the builder, run:

   ```bash
   sudo bash health-chart-golden-image.sh.tpl /path/to/copied/app
   ```

   The script installs dependencies from the copied `app/requirements.txt`, copies runtime files to `/opt/health-chart`, and writes `/opt/health-chart/.source-sha256` only when installation succeeds. Application files and the release marker remain owned by root and readable by the service user. It does not run the app, obtain database credentials, migrate schema, or seed chart data.
5. Capture the Golden AMI. Build or copy the same release into every deployment Region that needs it; AMI IDs are regional. Record the source digest with the AMI release record.
6. Update the existing regional AMI-selection input/SSM parameter to the resulting AMI ID. Review a fresh Terraform plan, apply the approved compute change, and refresh the ASG instances through the existing rollout process. Updating an AMI parameter or launch-template version alone does not replace already-running instances; use an [ASG instance refresh](https://docs.aws.amazon.com/autoscaling/ec2/userguide/asg-instance-refresh.html).

Rebuild the AMI after **every** runtime-source, template, static-asset, or requirement change. Do not change Terraform's checkout to a newer app release while selecting an older AMI. This source update itself does not bake an AMI, change a regional AMI parameter, deploy, or refresh instances.

## Release matching

Terraform and the AMI builder use the same runtime allowlist:

- Root `app/*.py` files and `app/requirements.txt`.
- Recursive `app/templates/` files ending in `.html`, `.jinja`, or `.jinja2`.
- Recursive `app/static/` files ending in `.css`, `.js`, `.mjs`, `.svg`, `.ico`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.avif`, `.gif`, `.woff`, `.woff2`, or `.ttf`.

Hidden paths and `__pycache__` are excluded. The builder rejects symlinks in the runtime tree. README files, local databases and environment files are not runtime assets. Keep secrets out of source files as well; a packaging allowlist cannot identify a credential embedded in valid application code. If a new runtime file type or package directory is introduced, update both allowlists together and run the packaging test.

For each allowed file, compute SHA256 over its exact bytes. Sort relative paths lexicographically and join `relative/path:sha256` lines with a single newline, with **no trailing newline**. SHA256 of that UTF-8 manifest is the release digest. File paths are part of the digest, so adding, removing, renaming or changing a nested template changes the expected release.

The user-data script compares Terraform's digest with the AMI's marker **before** configuring or starting the service and before any schema writes. A missing or mismatched marker stops bootstrap with an AMI/source mismatch message. Resolve it by selecting the matching AMI or rebuilding the intended release; do not bypass the check or manually rewrite the marker. This is release-consistency checking, not cryptographic AMI signing or a defense against an administrator modifying the image.

## Validate before rollout

From the lab directory:

```bash
python3 -m unittest discover -s terraform/modules/compute/tests -p 'test_application_packaging.py' -v
bash -n terraform/modules/compute/templates/health-chart-golden-image.sh.tpl
bash -n terraform/modules/compute/templates/health-chart-user-data.sh.tpl
```

The packaging tests need Terraform on `PATH`. They run offline in temporary directories, compare the Python and Terraform digest algorithms, check exclusions and nested assets, and prove stale release markers fail before schema setup. They do not install packages or call AWS. The launch template retains its user-data size guard even though the bootstrap is now small.

For a failed instance, inspect cloud-init output for the mismatch message, then check the selected regional AMI and its release record. For a verified release that fails later, inspect `journalctl -u health-chart`; database readiness and migration permissions remain separate from image/source matching.
