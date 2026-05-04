resource "hcloud_ssh_key" "autobid" {
  name       = "autobid-${var.client_slug}"
  public_key = var.ssh_public_key
}

resource "hcloud_firewall" "autobid" {
  name = "autobid-${var.client_slug}"

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "22"
    source_ips = ["0.0.0.0/0", "::/0"]
  }

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "80"
    source_ips = ["0.0.0.0/0", "::/0"]
  }

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "443"
    source_ips = ["0.0.0.0/0", "::/0"]
  }
}

resource "hcloud_server" "autobid" {
  name        = "autobid-${var.client_slug}"
  image       = var.image
  server_type = var.server_type
  location    = var.location
  ssh_keys    = [hcloud_ssh_key.autobid.id]
  firewall_ids = [hcloud_firewall.autobid.id]

  labels = {
    app    = "autobid"
    client = var.client_slug
  }
}
