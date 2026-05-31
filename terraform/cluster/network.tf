# Viceroy Cluster — network configuration

module "network" {
  source = "../modules/proxmox-network"

  for_each  = var.nodes
  node_name = each.key

  bridges = [
    {
      name      = "vmbr0"
      comment   = "Management network"
      vlan_aware = true
    },
    {
      name      = "vmbr1"
      comment   = "Services network"
      vlan_aware = true
    },
    {
      name      = "vmbr2"
      comment   = "Sandbox/agent network (isolated)"
      vlan_aware = true
    },
  ]
}
