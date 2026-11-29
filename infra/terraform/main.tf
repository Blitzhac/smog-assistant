# Part 9 GCP Infrastructure Skeleton — Activate ONLY when ready to start the GCP trial clock.
terraform {
  required_version = ">= 1.7.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

variable "gcp_project_id" {
  type = string
}

variable "gcp_region" {
  type    = string
  default = "asia-south1" # Mumbai (closest GCP region to Delhi NCR)
}

# Secret Manager slots (populate out-of-band; never put secret values in .tf files)
resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "GEMINI_API_KEY"
  replication {
    auto {}
  }
}
