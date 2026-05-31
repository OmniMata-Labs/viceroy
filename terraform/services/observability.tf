# Viceroy Services — Observability layer
# Monitoring endpoints are on the services VM via Docker Compose.
# This file defines any additional infrastructure-level monitoring resources.

# Observability services (Prometheus, Grafana, Loki) run as Docker containers
# on the services-vm. Their configuration is managed by:
# - docker/services-vm/compose.yml
# - configs/prometheus/prometheus.yml.j2
# - configs/loki/loki.yml.j2
# - ansible/roles/prometheus/
# - ansible/roles/grafana/
# - ansible/roles/loki/

# Sandbox pool for monitoring (if separate monitoring infra is needed)
# Typically not needed — monitoring runs on services-vm
