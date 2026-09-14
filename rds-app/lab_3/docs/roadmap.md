# Lab 3 architecture roadmap

Updated September 13, 2026. This roadmap distinguishes missing implementation from optional architectural changes. It is based on the latest Lab 3 Terraform and application source, not a reconstruction of a past AWS deployment.

## Accepted baseline

- Tokyo is the database hub. São Paulo is an application spoke that submits data to Tokyo.
- CloudFront and a `CLOUDFRONT`-scope WAF are the intended shared entry point. Regional WAFs are not automatically required.
- Health Chart is a synthetic demonstration application. A full clinical application is not a prerequisite for this lab.
- Authentication, failover, secret replication, and Lab 12d integration are deferred.
- Keeping the database secret in Tokyo is a valid choice. Regional replication is optional; a functioning lookup and network path are required either way.

## Current application work

The application upgrade adds a clinician-facing UI for selecting synthetic patients and posting, listing, and searching their clinical notes. Notes include a clinician name, note type, timestamp, and up to 4,000 characters. The application uses escaped output, body-based writes, input validation, and a local SQLite development option. MySQL remains the cloud data store; existing notes are preserved as unassigned legacy entries during schema initialization. Draft editing, simulated signing, linked amendments, and patient demographic editing now include transactional revision history and stale-version rejection. Signed notes retain the patient demographics recorded at signing. Source/assets are baked into the existing Golden AMI workflow with a source-digest check at startup to avoid the EC2 user-data size ceiling. The upgrade does not claim that the broader cloud deployment is corrected or live.

## Primary corrections — required for the intended deployment to work

| ID | Source defect | Required outcome |
| --- | --- | --- |
| P1 | Both regional VPC defaults overlap. The shared subnet module hardcodes every subnet under `10.10.*`. Subnet routes, peering associations, local VPC routes, and database ingress are incomplete. | Distinct VPC ranges; subnets derived from their VPC input; complete forward/return routes and narrowly scoped Tokyo database ingress. |
| P2 | São Paulo receives Tokyo's secret ARN while the application calls its local Secrets Manager endpoint. Its local endpoint does not provide access to Tokyo's secret, and no working remote endpoint path is configured. | Retrieve the existing Tokyo secret through the correct endpoint and an explicit reachable path. This correction does not require replication. |
| P3 | CloudFront has one Tokyo origin and no configured regional application route to São Paulo. | Deliberate routing to the São Paulo application with correct per-origin settings. Regional access is required; the particular hostname/path/geographic routing approach needs agreement. This is not failover. |
| P4 | Edge and Tokyo derive origin-authentication header names from different default application names. | A consistent per-origin header name and value, passed between stacks rather than independently reconstructed. |
| P5 | The global WAF module is defined, but regional roots disable it and the edge root does not instantiate or associate it. | One global WAF owner and an actual association with the shared distribution. |
| P6 | Existing WAF destination names do not start with the required prefix. Optional Firehose mode lacks required role wiring; direct S3 delivery policy and regional ownership also need correction. | Working global WAF log delivery for the selected mode, with correct naming, permissions, Region, and ownership. There is no requirement to operate every destination mode. |
| P7 | São Paulo reuses IAM roles whose CloudWatch and configuration-read grants are scoped to Tokyo resources. | Scoped permissions for the actual regional log groups and configuration parameters. Reusing a role is valid when its grants match both uses. |
| P8 | Regional listeners do not depend on certificate validation; multiple stacks independently manage shared validation CNAMEs. | Wait for issued certificates and give shared DNS records one state owner so another stack's teardown cannot remove them. Ownership details remain to be discussed. |

Evidence: [subnets](../terraform/modules/network/subnets.tf), [private routes](../terraform/modules/network/route_tables.tf), [TGW configuration](../terraform/modules/tgw/tgw.tf), [spoke inputs](../terraform/infrastructure/regions/sao_paulo/main.tf), [CloudFront](../terraform/modules/edge/cloudfront_distributions.tf), [edge inputs](../terraform/edge/edge_deploy/main.tf), [IAM telemetry grants](../terraform/modules/iam/policies_observability.tf), [regional certificate configuration](../terraform/modules/compute/acm_certificates.tf).

## Operational corrections — needed for a repeatable lab

These are real defects or missing procedures, but are separate from the primary hub/spoke packet path.

- Define a reliable way to roll application/AMI changes onto existing ASG instances. Resolve duplicate target-group attachment ownership. Automatic refresh is a deployment option; merely changing `$Latest` is not proof that running instances were updated.
- Correct regional database dashboard queries, collect application errors explicitly, and use configurable SNS recipients with confirmed subscriptions.
- Document regional golden AMIs, four-stack dependencies, backend configuration, deployment checks, and reverse teardown order. Do not create unused NAT gateways without an agreed purpose.
- Make supported inputs truthful: the Terraform minimum must support native backend locking; MySQL-only code must not advertise unsupported database engines; supplied database usernames must be honored.
- Make database TLS, encryption, valid storage sizing, and log retention explicit for the selected lab settings. Review existing database replacement implications before changing storage encryption. Do not add mandatory destroy guardrails.
- Keep data out of unintended log copies: body-based note submissions are part of the application upgrade; general SQL logging and infrastructure retention still need explicit settings.

## Deferred choices — do not block the application upgrade

| Topic | Status |
| --- | --- |
| Regional secret replication | Optional. Revisit after establishing direct Tokyo-secret access; copying credentials is distinct from copying patient notes. |
| Failover and disaster recovery | Deferred by the user. Define recovery objectives and permitted recovery locations later. |
| Cognito / authentication | Out of current scope. Retain the shared synthetic demonstration workspace. |
| Submission-only spoke permissions | Record the requirement before enforcing it. The current application and shared database credential also allow reads. |
| Database Multi-AZ and broader resilience | Future architecture work, separate from the existence of a regional application spoke. |
| More WAF log destinations or a custom transformation Lambda | Add only for a concrete need after one working log path exists. |
| Health Chart naming migration | Application/code naming is included in the upgrade. Terraform moved blocks preserve address ownership; review physical replacements before applying. Backend destinations now use the user-selected bucket and keys in the Lab 3 overview; state migration has not been performed. |
| Lab 12d connection | Await separate user instructions after Lab 3 corrections. |

## Acceptance for the primary correction phase

Validate all four roots, then review plans for the intended backend and local inputs. Demonstrate the Tokyo and São Paulo entry paths with synthetic notes; verify the Tokyo database write, secret retrieval, global WAF blocking, and actual regional telemetry. A passing Terraform validation alone is not sufficient. Runtime checks and deployments require the later correction/deployment phase; none are claimed by this roadmap.
