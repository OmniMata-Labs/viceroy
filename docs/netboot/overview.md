# NetBoot Overview

Viceroy includes an optional PXE/iPXE network boot infrastructure for
automated bare-metal provisioning.

## Components

- **dnsmasq** — DHCP proxy providing PXE boot options
- **nginx** — HTTP server hosting installers and answer files
- **provision-api** — FastAPI callback receiver tracking provisioning progress
- **iPXE scripts** — Per-node boot scripts generated from config.yml

## How It Works

1. A bare-metal node boots and requests a DHCP lease
2. dnsmasq (proxy mode) provides the iPXE binary
3. iPXE chainloads the default `boot.ipxe` script
4. The script routes to a per-node script based on MAC address
5. The node boots the Ubuntu installer with a cloud-init autoinstall file
6. After installation, the node calls back to the provision-api
7. The provision-api marks the node as ready

## When to Use

Use NetBoot when:
- Adding new bare-metal nodes to an existing cluster
- Reprovisioning a node from scratch
- Setting up a multi-node cluster for the first time

## Configuration

NetBoot is configured in the `netboot` section of `config.yml`:

```yaml
netboot:
  enabled: true
  server_ip: 10.0.0.1
  http_port: 8080
  nodes:
    - name: pve01
      mac: "aa:bb:cc:dd:ee:ff"
      ip: 10.0.0.1
      role: proxmox
```

## Setup

See [Bootstrap MinIO](../operations/runbooks/bootstrap-minio.md) for the
initial bootstrap sequence and the
[getting-started guide](../getting-started/single-node.md) for end-to-end
deployment.
