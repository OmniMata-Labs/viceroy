# Proxmox Network Module — bridge definitions
#
# Manages Linux bridge interfaces on Proxmox nodes.
# Bridges are referenced by LXC containers and VMs for network attachment.

resource "proxmox_virtual_environment_network_linux_bridge" "bridge" {
  for_each = { for b in var.bridges : b.name => b }

  node_name = var.node_name
  name      = each.value.name

  ports     = each.value.ports != "" ? [each.value.ports] : []
  vlan_aware = each.value.vlan_aware

  address = each.value.cidr != "" ? each.value.cidr : null
  gateway = each.value.gateway != "" ? each.value.gateway : null

  comment = each.value.comment != "" ? each.value.comment : "Managed by Viceroy"
}
