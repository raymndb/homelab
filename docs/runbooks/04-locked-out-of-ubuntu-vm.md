# locked out of the new ubuntu VM

- **when:** 2026-11-13, first login to `docker-host` from the proxmox console.
- **symptom:** the VM asked for a login and password i didn't remember setting.
- **cause:** the ubuntu installer's Profile screen (name, server name, username, password) is easy to click through and forget.
- **fix:** the VM was empty, so i deleted it and reinstalled, writing down the credentials this time. (alternative: GRUB → recovery mode → root shell → `passwd <user>`.)
- **lesson:** record every credential in a password manager the moment you create it.
