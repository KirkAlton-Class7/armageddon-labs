# Health Chart — Lab 3

A clinician-facing interface for selecting synthetic patients and creating, browsing, and searching their clinical notes. This is a cloud architecture lab: Tokyo is the database hub and São Paulo is an application spoke. CloudFront and a global WAF are the intended shared entry point.

The application adds patient charts and clinical note fields while preserving existing notes as unassigned legacy entries. Local development can use SQLite without AWS. The interface has Health Chart branding; it is not affiliated with Epic or MyChart. No login, Cognito, or patient-level authorization is implemented in this iteration. Use synthetic content only; this is a shared demonstration workspace.

- [Application setup, endpoints, tests, and deployment packaging](app/README.md)
- [Primary corrections and deferred architecture roadmap](docs/roadmap.md)

## Application deployment

Application source lives in `app/`. The compute module packages that source and its assets into EC2 user data. The service is named `health-chart` and runs from `/opt/health-chart`; the load balancer continues to send application traffic to port 80. Its health check uses `/health` to test application liveness separately from database-dependent pages.

Prepare an AMI in each application Region using the updated [golden-image instructions](terraform/modules/compute/templates/health-chart-golden-image.sh.tpl). Register the correct regional AMI IDs in the parameters consumed by each regional stack. Existing AMIs must contain the new server dependencies before they can run the new application.

Terraform source validation and a successful local UI test do not establish cloud deployment readiness. Review the open items in the roadmap before deploying. In particular, São Paulo's database/secret access and the shared edge wiring remain to be corrected.

The existing ASG uses the latest launch-template version for new instances. A launch-template update alone does not replace existing instances: plan an explicit rolling refresh after AMI and user-data changes. Automatic rollout configuration is pending discussion. Do not destroy an ASG simply to update the application.

## Stack ownership

| Root | Responsibility |
| --- | --- |
| `terraform/infrastructure/regions/tokyo` | Hub application, database, regional network and telemetry |
| `terraform/infrastructure/regions/sao_paulo` | Spoke application, regional network and telemetry |
| `terraform/connectivity/tgw_connections` | Connectivity between the regional Transit Gateways |
| `terraform/edge/edge_deploy` | Shared CloudFront entry point and edge configuration |

Terraform labels and application naming use `health-chart`. Moved blocks preserve renamed resource addresses in existing state. The historical `rds-app/lab_3` repository path and backend keys remain so the change does not silently create a separate deployment. Physical resource names may still require replacement; review plans before applying the rename. Secret and configuration paths are renamed consistently with their Terraform references; regional credential lookup behavior remains pending its separate correction. Apply the Tokyo root before dependent roots so remote-state consumers can read the renamed outputs.

No AWS deployment or state migration is part of this application change. Keep each stack's backend and local variables consistent; do not change state keys to obtain the new application branding.

The checked-in Terraform graph images are historical deployment snapshots. Regenerate graphs after the architecture corrections; they are not the current source of truth.
