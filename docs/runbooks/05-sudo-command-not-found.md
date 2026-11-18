# `sudo: command not found`

- **when:** 2026-11-13, running the docker setup commands.
- **symptom:** `-bash: sudo: command not found` at a `root@home` prompt.
- **cause:** i had SSH'd into the **proxmox host** (its Tailscale IP) instead of the ubuntu VM. proxmox runs as root and has no `sudo`, and docker shouldn't go on the host anyway.
- **fix:** `exit`, then `ssh <user>@192.168.1.190` at home, or from outside jump through the host:
  ```
  ssh -J root@<proxmox-tailscale-ip> <user>@192.168.1.190
  ```
- **lesson:** check the prompt before running anything: `root@home` is the hypervisor, `<user>@docker-host` is the VM.
