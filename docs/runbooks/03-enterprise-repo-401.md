# updates fail with "401 Unauthorized" from enterprise.proxmox.com

- **when:** 2026-11-04, first `apt update` after install (Proxmox VE 9 on Debian trixie).
- **symptom:** `Err: https://enterprise.proxmox.com/debian/pve trixie InRelease 401 Unauthorized`, the same for `ceph-squid`, then `The repository ... is not signed`.
- **cause:** a fresh install enables the paid **enterprise** repos by default. without a subscription key the server rejects the request.
- **fix:** Node → Updates → Repositories: disabled the `pve` and `ceph-squid` enterprise entries, added the **No-Subscription** repo, refreshed and upgraded.
- **lesson:** switching to the no-subscription repo is the first post-install step on any free proxmox install. ceph repos aren't needed on a single node.
