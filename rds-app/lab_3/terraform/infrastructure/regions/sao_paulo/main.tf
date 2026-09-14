# ----------------------------------------------------------------
# SAO PAULO MAIN — MODULES
# ----------------------------------------------------------------

# ----------------------------------------------------------------
# MODULE — NETWORK
# ----------------------------------------------------------------

module "network" {
  source = "../../../modules/network"

  providers = { aws.regional = aws }

  # Identity and Naming
  context     = local.context
  account_id  = local.account_id
  name_prefix = local.name_prefix
  name_suffix = local.name_suffix

  # VPC Configuration
  vpc_cidr = var.vpc_cidr
  azs      = local.azs

  # Demo Metadata (Not used for deployment)
  demo_owner = var.demo_owner #DEMO: Root variable var.demo_owner is passed into module variable demo_owner
}

# ----------------------------------------------------------------
# MODULE — SECURITY
# ----------------------------------------------------------------

module "security" {
  source = "../../../modules/security"

  providers = { aws.regional = aws }

  # Identity and Naming
  context     = local.context
  account_id  = local.account_id
  name_prefix = local.name_prefix
  name_suffix = local.name_suffix

  # VPC Context
  vpc_cidr = module.network.vpc_cidr
  vpc_id   = module.network.vpc_id

  # WAF
  create_waf = false

  # WAF Logging Configuration
  waf_log_retention_days             = var.waf_log_retention_days
  enable_waf_sampled_requests_only   = var.enable_waf_sampled_requests_only
  enable_direct_service_log_delivery = var.enable_direct_service_log_delivery

  waf_log_mode            = local.waf_log_mode
  waf_log_destination_arn = module.observability.waf_log_destination_arn

  waf_log_bucket_arn = module.observability.waf_log_bucket_arn
  waf_log_bucket_id  = module.observability.waf_log_bucket_id
}

# # ----------------------------------------------------------------
# # MODULE — IAM
# # ----------------------------------------------------------------

# module "iam" {
#   source = "../../modules/iam"

#   providers = {
#     aws.regional = aws
#   }

#   # Identity and Naming
#   context     = local.context
#   account_id  = local.account_id
#   name_prefix = local.name_prefix
#   name_suffix = local.name_suffix

#   # Logging Permissions
#   enable_direct_service_log_delivery = module.security.enable_direct_service_log_delivery
#   waf_log_mode                       = local.waf_log_mode

#   # Log Destinations
#   vpc_flow_log_group_arn      = module.observability.vpc_flow_log_group_arn
#   waf_firehose_log_group_arn  = module.observability.waf_firehose_log_group_arn
#   waf_firehose_log_bucket_arn = module.observability.waf_firehose_log_bucket_arn
#   waf_direct_log_group_arn    = module.observability.waf_direct_log_group_arn

#   # Secrets Access
#   db_secret_arn = data.terraform_remote_state.tokyo.outputs.db_secret_arn
# }

# # ----------------------------------------------------------------
# # MODULE — IAM
# # ----------------------------------------------------------------

# module "iam" {
#   source = "../../modules/iam"

#   providers = {
#     aws.regional = aws
#   }

#   # Identity and Naming
#   context     = local.context
#   account_id  = local.account_id
#   name_prefix = local.name_prefix
#   name_suffix = local.name_suffix

#   # Logging Permissions
#   enable_direct_service_log_delivery = module.security.enable_direct_service_log_delivery
#   waf_log_mode                       = local.waf_log_mode

#   # Log Destinations (FROM TOKYO — GLOBAL OWNERSHIP)

#   # Always-on → direct
#   vpc_flow_log_group_arn   = data.terraform_remote_state.tokyo.outputs.vpc_flow_log_group_arn
#   waf_direct_log_group_arn = data.terraform_remote_state.tokyo.outputs.waf_direct_log_group_arn

#   # Conditional (Firehose) → guarded
#   waf_firehose_log_group_arn = try(
#     data.terraform_remote_state.tokyo.outputs.waf_firehose_log_group_arn,
#     null
#   )

#   waf_firehose_log_bucket_arn = try(
#     data.terraform_remote_state.tokyo.outputs.waf_firehose_logs_bucket_arn,
#     null
#   )

#   # Secrets Access (ALWAYS REQUIRED → no try)
#   db_secret_arn = data.terraform_remote_state.tokyo.outputs.db_secret_arn
# }

# ----------------------------------------------------------------
# MODULE — COMPUTE
# ----------------------------------------------------------------

module "compute" {
  source = "../../../modules/compute"

  providers = {
    aws.regional = aws
  }

  # Identity and Naming
  context     = local.context
  name_prefix = local.name_prefix
  name_suffix = local.name_suffix

  # DNS Context
  dns_context = local.dns_context
  zone_id     = data.terraform_remote_state.tokyo.outputs.zone_id

  # VPC Context
  vpc_id = module.network.vpc_id

  # Security Groups
  health_chart_asg_sg_id = module.security.health_chart_asg_sg_id
  alb_origin_sg_id       = module.security.alb_origin_sg_id

  # IAM Roles
  iam_role_health_chart_name         = data.terraform_remote_state.tokyo.outputs.health_chart_role_name
  health_chart_instance_profile_name = data.terraform_remote_state.tokyo.outputs.health_chart_instance_profile_name
  # Network Subnets
  public_subnet_ids      = module.network.public_subnet_ids
  private_app_subnet_ids = module.network.private_app_subnet_ids

  # Subnet Metadata
  public_subnet_tags      = module.network.public_subnet_tags
  private_app_subnet_tags = module.network.private_app_subnet_tags

  # Application Secrets
  db_secret_arn = data.terraform_remote_state.tokyo.outputs.db_secret_arn
  # ALB Logging
  alb_access_logs_prefix = var.alb_access_logs_prefix
  alb_log_s3             = var.alb_log_s3
  alb_logs_bucket_id     = module.observability.alb_logs_bucket_id

  # Edge Integration
  edge_auth_header_name = local.edge_auth_header_name
  edge_auth_value       = random_password.edge_auth_value.result

  # Network Dependencies
  ec2_vpc_endpoints_ready = module.network.ec2_vpc_endpoints_ready

  # AMI ID
  ami_id = data.aws_ssm_parameter.golden_health_chart.value

  # Certificate Validation — Regional TLS (ALB)
  #health_chart_cert_validation_fqdns = module.compute.health_chart_cert_validation_fqdns
}


# ----------------------------------------------------------------
# MODULE — DNS
# ----------------------------------------------------------------

module "dns" {
  source = "../../../modules/dns"

  providers = {
    aws.regional = aws
  }

  # Identity and Naming
  context     = local.context
  name_prefix = local.name_prefix
  name_suffix = local.name_suffix

  # DNS Context
  dns_context = local.dns_context

  # Route53 Configuration
  manage_route53_in_terraform = false # Tokyo (Hub) will manage Rout53 decisions. Hardcode as false to avoid state drift. 
  route53_private_zone        = var.route53_private_zone
  is_dns_writer               = var.is_dns_writer

  # ALB (Origin)
  health_chart_public_alb_dns_name = module.compute.alb_dns_name
  health_chart_public_alb_zone_id  = module.compute.alb_zone_id
}

# ----------------------------------------------------------------
# MODULE — OBSERVABILITY
# ----------------------------------------------------------------

module "observability" {
  source = "../../../modules/observability"

  providers = {
    aws.regional = aws
  }

  # Identity and Naming
  context       = local.context
  account_id    = local.account_id
  name_prefix   = local.name_prefix
  name_suffix   = local.name_suffix
  bucket_suffix = local.bucket_suffix

  # Network Context
  vpc_id = module.network.vpc_id

  # ALB Logging
  alb_access_logs_prefix = var.alb_access_logs_prefix
  alb_log_s3             = var.alb_log_s3

  # Database Monitoring
  enable_db_observability = var.enable_db_observability
  db_identifier           = data.terraform_remote_state.tokyo.outputs.db_identifier

  # Compute Metrics
  health_chart_public_alb_arn_suffix = module.compute.health_chart_public_alb_arn_suffix
  health_chart_asg_tg_arn_suffix     = module.compute.health_chart_asg_tg_arn_suffix
  health_chart_asg_name              = module.compute.health_chart_asg_name

  # WAF Integration
  waf_log_mode          = local.waf_log_mode
  health_chart_waf_name = module.security.health_chart_waf_name
  health_chart_waf_arn  = module.security.health_chart_waf_arn

  # IAM Integration
  vpc_flow_log_role_arn = data.terraform_remote_state.tokyo.outputs.vpc_flow_log_role_arn
}

# ----------------------------------------------------------------
# MODULE — TRANSIT GATEWAY (SAO PAULO SPOKE)
# ----------------------------------------------------------------

module "tgw" {
  source = "../../../modules/tgw"

  providers = {
    aws.regional = aws
  }

  # Identity and Naming
  context     = local.context
  name_prefix = local.name_prefix
  name_suffix = local.name_suffix

  # TGW Role
  tgw_role = var.tgw_role

  # Networking
  vpc_id = module.network.vpc_id

  private_app_subnet_ids = module.network.private_app_subnet_ids

  # Tagging
  tgw_tags = var.tgw_tags
}