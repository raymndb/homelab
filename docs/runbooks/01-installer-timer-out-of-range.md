# installer aborts: "Unable to set up timer: out of range"

- **when:** 2026-11-04, first proxmox install, right as the installer tried to get an IP over DHCP.
- **symptom:** `Unable to set up timer: out of range`, then `installation aborted - unable to continue`.
- **cause:** the HP's BIOS clock had a wildly wrong date (year 2177), common on office PCs that sat unplugged. an out-of-range system time breaks the installer's DHCP timers.
- **fix:** F10 into the BIOS → set the correct date and time → save → reboot from USB and rerun the installer.
- **follow-up:** if the date resets after unplugging, replace the CR2032 CMOS battery.
- **status:** fixed.
- **lesson:** on used hardware, check the BIOS clock and update the BIOS *before* installing anything.
