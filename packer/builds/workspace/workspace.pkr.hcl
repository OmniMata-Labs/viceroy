# Viceroy Workspace Template — Packer build definition
# Clones from service template and adds code-server and dev tools.

source "proxmox-clone" "workspace" {
  proxmox_url              = var.proxmox_api_url
  username                 = var.proxmox_api_token_id
  token                    = var.proxmox_api_token_secret
  node                     = var.proxmox_node
  insecure_skip_tls_verify = var.proxmox_skip_tls_verify

  clone_vm_id = var.service_template_id
  vm_id       = var.workspace_template_id
  vm_name     = "viceroy-workspace-template"
  template_description = "Viceroy workspace template with code-server and dev tools"

  cores  = 4
  memory = 8192

  os      = "l26"
  qemu_agent = true

  scsi_controller = "virtio-scsi-single"

  network_adapters {
    model    = "virtio"
    bridge   = "vmbr0"
    firewall = false
  }

  ssh_username         = var.ssh_username
  ssh_private_key_file = var.ssh_private_key_file
  ssh_timeout          = "15m"
}

build {
  sources = ["source.proxmox-clone.workspace"]

  provisioner "shell" {
    scripts = [
      "${path.root}/scripts/00-code-server.sh",
      "${path.root}/scripts/01-dev-tools.sh",
    ]
    execute_command = "sudo bash '{{ .Path }}'"
  }

  # Clean up for template
  provisioner "shell" {
    inline = [
      "sudo cloud-init clean --logs --seed",
      "sudo truncate -s 0 /etc/machine-id",
      "sudo apt-get -y autoremove",
      "sudo apt-get -y clean",
      "sudo sync",
    ]
  }
}
