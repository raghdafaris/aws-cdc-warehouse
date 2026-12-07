variable "project" {
  description = "Name prefix for every resource."
  type        = string
  default     = "fieldops-cdc"
}

variable "region" {
  description = "AWS Region. New-experience accounts in Canada are assigned us-east-2."
  type        = string
  default     = "us-east-2"
}

variable "my_ip_cidr" {
  description = "Your public IP as a /32 CIDR (e.g. 203.0.113.7/32). Only this address can reach the databases from the internet."
  type        = string

  validation {
    condition     = can(cidrhost(var.my_ip_cidr, 0)) && endswith(var.my_ip_cidr, "/32")
    error_message = "Use a single address in CIDR form, ending in /32."
  }
}

variable "vpc_cidr" {
  description = "Address range for the VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "source_db_publicly_accessible" {
  description = "Open the source database to my_ip_cidr so the simulator on your laptop can write to it. Set to false when you are not seeding data."
  type        = bool
  default     = true
}

variable "enable_warehouse" {
  description = "Phase 2 switch: creates Redshift Serverless and the zero-ETL integration. Needs the Paid plan. Leave false on the Free plan."
  type        = bool
  default     = false
}

variable "redshift_base_rpu" {
  description = "Redshift Serverless base capacity. 4 is the smallest allowed."
  type        = number
  default     = 4
}
