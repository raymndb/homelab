# "sent an invalid response" opening jellyfin

- **when:** 2026-11-13, opening jellyfin remotely over Tailscale for the setup wizard.
- **symptom:** the browser showed *The connection for this site is not secure — <tailscale-ip> sent an invalid response.*
- **cause:** the browser used `https://`, but jellyfin serves plain HTTP on port 8096.
- **fix:** typed the full `http://<docker-host-tailscale-ip>:8096` and continued past the HTTPS-only warning. Tailscale already encrypts the traffic.
- **lesson:** proxmox is `https://…:8006`; most self-hosted apps are `http://…:<port>` unless a reverse proxy adds HTTPS.
