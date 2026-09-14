# Health Chart — Lab 3

A clinician-facing interface for selecting synthetic patients and creating, editing, signing, and amending their clinical notes. This is a cloud architecture lab: Tokyo is the database hub and São Paulo is an application spoke. CloudFront and a global WAF are the intended shared entry point.

The application includes editable demographics, draft revisions, simulated signing with locked note/patient snapshots, and linked amendments. Existing notes without patient associations remain unassigned legacy entries. Local development can use SQLite without AWS. The interface has Health Chart branding; it is not affiliated with Epic or MyChart. No login, Cognito, or patient-level authorization is implemented in this iteration. Use synthetic content only; this is a shared demonstration workspace.

- [Application setup, endpoints, tests, and deployment packaging](app/README.md)
- [Golden AMI packaging and application rollout](docs/application-packaging.md)
- [Primary corrections and deferred architecture roadmap](docs/roadmap.md)

## Application deployment

The default public application URL is `https://health-chart.kirkdevsecops.com`. The edge root derives it from `app` and `root_domain`; local variable overrides can change it. The root domain also aliases CloudFront. These addresses serve the upgraded application only after the corresponding AWS deployment and DNS changes.

Application source lives in `app/`. The Golden AMI contains that source and its assets. Small EC2 user data verifies a matching source digest before starting the service. The service is named `health-chart` and runs from `/opt/health-chart`; the load balancer continues to send application traffic to port 80. Its health check uses `/health` to test application liveness separately from database-dependent pages.

Prepare an AMI in each application Region using the updated [golden-image instructions](terraform/modules/compute/templates/health-chart-golden-image.sh.tpl). Register the correct regional AMI IDs in the parameters consumed by each regional stack. The AMIs must contain the exact tested application release and its dependencies. Every runtime-source change requires a matching AMI rebuild; follow the [packaging runbook](docs/application-packaging.md).

Terraform source validation and a successful local UI test do not establish cloud deployment readiness. Review the open items in the roadmap before deploying. In particular, São Paulo's database/secret access and the shared edge wiring remain to be corrected.

The existing ASG uses the latest launch-template version for new instances. A launch-template update alone does not replace existing instances: plan an explicit rolling refresh after AMI and user-data changes. Automatic rollout configuration is pending discussion. Do not destroy an ASG simply to update the application.

## Stack ownership

| Root | Responsibility |
| --- | --- |
| `terraform/infrastructure/regions/tokyo` | Hub application, database, regional network and telemetry |
| `terraform/infrastructure/regions/sao_paulo` | Spoke application, regional network and telemetry |
| `terraform/connectivity/tgw_connections` | Connectivity between the regional Transit Gateways |
| `terraform/edge/edge_deploy` | Shared CloudFront entry point and edge configuration |

Terraform labels and application naming use `health-chart`. Moved blocks preserve renamed resource addresses in existing state. The historical `rds-app/lab_3` repository path remains. Backend destinations use the explicitly selected bucket and keys below; existing remote state has not been migrated. Physical resource names may still require replacement; review plans before applying the rename. Secret and configuration paths are renamed consistently with their Terraform references; regional credential lookup behavior remains pending its separate correction. Apply the Tokyo root before dependent roots so remote-state consumers can read the renamed outputs.

## Terraform state destinations

All four roots use bucket `theowaf-class7-kirk`. The configured bucket region remains `us-west-2`, with encryption and S3 state locking enabled. Remote-state readers use the same bucket and matching regional keys.

| Stack | State key |
| --- | --- |
| Tokyo | `armageddon/lab-3/dev/tokyo/terraform.tfstate` |
| São Paulo | `armageddon/lab-3/dev/sao-paulo/terraform.tfstate` |
| TGW connections | `armageddon/lab-3/dev/tgw-connections/terraform.tfstate` |
| Edge | `armageddon/lab-3/dev/edge-deploy/terraform.tfstate` |

These are source-configuration changes only. No bucket was created, state object moved, backend reinitialized, or AWS deployment performed. An existing deployment requires an intentional state migration before planning against these new destinations.

The checked-in Terraform graph images are historical deployment snapshots. Regenerate graphs after the architecture corrections; they are not the current source of truth.
