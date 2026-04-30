# Hetzner Terraform Starter

This module provisions the base CX22-style VPS, SSH key, and firewall for one customer instance.

Example:

```sh
terraform init
terraform apply \
  -var "hcloud_token=$HCLOUD_TOKEN" \
  -var "client_slug=elektro-mueller" \
  -var "ssh_public_key=$(cat ~/.ssh/id_ed25519.pub)"
```

DNS is still handled by `scripts/onboard-client.sh` through Cloudflare API env values, or manually if those env values are not set.
