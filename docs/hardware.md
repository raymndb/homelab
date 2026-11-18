# hardware

## current: repurposed SFX gaming PC (in service since 2026-11-12)

no GPU. replaced the HP Pavilion, whose only drive was a slow HDD.

| Part    | Installed                     | Notes                                             |
| ------- | ----------------------------- | ------------------------------------------------- |
| CPU     | Intel Core i7-12700K          | 12 cores / 20 threads; UHD 770 iGPU with Quick Sync for Jellyfin |
| RAM     | 32 GB DDR5-6000               | room for several VMs                              |
| Storage | 1 TB NVMe SSD                 | Proxmox + VMs                                     |
| PSU     | 650 W SFX (modular)           | headroom for a GPU later                          |
| Case    | SSUPD Meshroom S v2           | small form factor; 2 × 3.5" drives behind the motherboard |
| Cooling | Arctic Liquid Freezer 240 AIO |                                                   |

BIOS: updated, VT-x/VT-d on, Restore on AC Power Loss on.

## storage plan

**buying:** 2 × WD Red Plus 12 TB (WD120EFBX) as a ZFS mirror (`tank`), 12 TB usable with a full second copy. CMR, rated for 24/7 NAS use, and quieter than IronWolf, which matters for a box living in a drawer.

| Option | Model | Pick it if | Trade-off |
| ------ | ----- | ---------- | --------- |
| **WD Red Plus 12 TB** (pick) | WD120EFBX | want it quiet and cool | usually a little more per TB |
| Seagate IronWolf 12 TB | ST12000VN0008 | it's on sale | slightly louder seeks |
| Seagate Exos 12 TB (recertified) | ST12000NM0008 | lowest cost per TB | loud, recertified |

also ordering:
- 2 × 90° angled SATA data cables (SSUPD recommends angled cables for HDDs in this case)
- a SATA power cable for the modular SFX PSU

buying notes:
- buy the two drives from different sellers/orders so they're less likely to fail together
- check price per TB on the day (~$35–40/TB new for Red Plus right now)
- count the SATA ports on the ITX board and check if they point up or sideways before ordering

## retired: HP Pavilion Desktop 590-p0xxx (2026-11-02 → 2026-11-12)

mini tower. this is where the lab started.

| Part      | Installed                                   | Upgrade room                                    |
| --------- | ------------------------------------------- | ----------------------------------------------- |
| CPU       | Intel Core i3-8100 (4 cores, UHD 630 with Quick Sync) | LGA1151, H370 chipset: 8th/9th-gen i5/i7 |
| RAM       | 8 GB DDR4 (1 stick)                         | 2 slots, 32 GB max                              |
| Storage   | 1 TB HDD (confirmed with `lsblk`, `ROTA 1`) | free M.2 2280 (NVMe), free 2.5" bay, 5.25" bay  |
| Expansion | none                                        | PCIe x16 and PCIe x1, both free                 |
| Network   | gigabit ethernet                            | Wi-Fi card in M.2 2230 (unused by Proxmox)      |
| PSU       | 180 W or 310 W (never checked the label)    | decides whether a slot-powered GPU fits         |

the original plan was an NVMe SSD + a second 8 GB stick. once i realized proxmox was sitting on a spinning HDD, i swapped in my old SFX PC instead, which already had everything the HP would've needed and more.
