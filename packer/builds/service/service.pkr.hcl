# Viceroy Service Template — Packer build definition
# Clones from base template and adds Docker Engine.

source "proxmox-clone" "service" {
  proxmox_url              = var.proxmox_api_url
  username                 = var.proxmox_api_token_id
  token                    = var.proxmox_api_token_secret
  node                     = var.proxmox_node
  insecure_skip_tls_verify = var.proxmox_skip_tls_verify

  clone_vm_id = var.base_template_id
  vm_id       = var.service_template_id
  vm_name     = "viceroy-service-template"
  template_description = "Viceroy service template with Docker Engine"

  cores  = 2
  memory = 4096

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
  sources = ["source.proxmox-clone.service"]

  provisioner "shell" {
    scripts = [
      "${path.root}/scripts/00-docker.sh",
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
