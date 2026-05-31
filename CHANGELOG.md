# Changelog

All notable changes to Viceroy will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial project structure and bootstrap framework
- Source available licensing (free for individuals, commercial license required for businesses)
- Python provider architecture (storage and database providers)
- Include-aware YAML config loader
- Config validation and generation pipeline
- Packer build definitions (base, GPU, service, workspace images)
- Terraform modules (proxmox-lxc, proxmox-vm, proxmox-network, sandbox-pool)
- Ansible roles for all platform services
- Docker Compose stacks for services-vm and agents-vm
- Workspace lifecycle management (janitor and manager API)
- Sandbox provisioning and watchdog scripts
- Woodpecker CI/CD pipelines
- Complete documentation set with ADRs and runbooks
