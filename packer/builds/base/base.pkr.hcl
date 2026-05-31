# Viceroy Base Template — Packer build definition
# Creates the foundational Ubuntu 24.04 template that all other templates
# are cloned from.

source "proxmox-iso" "base" {
  proxmox_url              = var.proxmox_api_url
  username                 = var.proxmox_api_token_id
  token                    = var.proxmox_api_token_secret
  node                     = var.proxmox_node
  insecure_skip_tls_verify = var.proxmox_skip_tls_verify

  vm_id                = var.base_template_id
  vm_name              = "viceroy-base-template"
  template_description = "Viceroy base Ubuntu 24.04 template"

  iso_url          = var.iso_url
  iso_checksum     = var.iso_checksum
  iso_storage_pool = var.iso_storage_pool
  unmount_iso      = true

  os      = "l26"
  qemu_agent = true

  cores  = 2
  memory = 2048

  scsi_controller = "virtio-scsi-single"

  disks {
    type              = "scsi"
    disk_size         = "32G"
    storage_pool      = var.template_storage_pool
    format            = "raw"
  }

  network_adapters {
    model    = "virtio"
    bridge   = "vmbr0"
    firewall = false
  }

  cloud_init              = true
  cloud_init_storage_pool = var.template_storage_pool

  http_directory = "${path.root}/http"

  boot_command = [
    "<esc><wait>",
    "e<wait>",
    "<down><down><down><end>",
    "<bs><bs><bs><bs><wait>",
    "autoinstall ds=nocloud-net\\;s=http://{{ .HTTPIP }}:{{ .HTTPPort }}/ ---<wait>",
    "<f10><wait>"
  ]

  boot      = "order=scsi0;ide2;net0"
  boot_wait = "10s"

  ssh_username         = var.ssh_username
  ssh_private_key_file = var.ssh_private_key_file
  ssh_timeout          = "30m"
  ssh_port             = 22
}

build {
  sources = ["source.proxmox-iso.base"]

  # Update system packages
  provisioner "shell" {
    scripts = [
      "${path.root}/scripts/00-update.sh",
      "${path.root}/scripts/01-packages.sh",
      "${path.root}/scripts/02-hardening.sh",
    ]
    execute_command = "sudo bash '{{ .Path }}'"
  }

  # Inject SSH public key
  provisioner "shell" {
    inline = [
      "mkdir -p /home/${var.ssh_username}/.ssh",
      "echo '${var.ssh_public_key}' >> /home/${var.ssh_username}/.ssh/authorized_keys",
      "chown -R ${var.ssh_username}:${var.ssh_username} /home/${var.ssh_username}/.ssh",
      "chmod 700 /home/${var.ssh_username}/.ssh",
      "chmod 600 /home/${var.ssh_username}/.ssh/authorized_keys",
    ]
    execute_command = "sudo bash -c '{{ .Vars }} {{ .Path }}'"
  }

  # Clean up for template
  provisioner "shell" {
    inline = [
      "sudo cloud-init clean --logs --seed",
      "sudo truncate -s 0 /etc/machine-id",
      "sudo rm -f /var/lib/dbus/machine-id",
      "sudo apt-get -y autoremove",
      "sudo apt-get -y clean",
      "sudo sync",
    ]
  }
}
