# hardware

repurposed SFX gaming PC, in service since 2026-11-12.

no GPU.

| Part    | Installed                     | Notes                                             |
| ------- | ----------------------------- | ------------------------------------------------- |
| CPU     | Intel Core i7-12700K          | 12 cores / 20 threads; UHD 770 iGPU with Quick Sync for Jellyfin |
| RAM     | 32 GB DDR5-6000               | room for several VMs                              |
| Storage | 1 TB NVMe (Samsung 970 EVO Plus) | Proxmox + VMs                                  |
| PSU     | 650 W SFX (modular)           | headroom for a GPU later                          |
| Case    | SSUPD Meshroom S v2           | small form factor; 2 × 3.5" drives behind the motherboard |
| Cooling | Arctic Liquid Freezer 240 AIO |                                                   |

BIOS: updated, VT-x/VT-d on, Restore on AC Power Loss on.

temps (2026-11-29): 25°C idle, 63°C peak after ~2 min with all 20 threads loaded.

## storage plan

**to buy:** 2 × WD Red Plus 12 TB (WD120EFBX) as a ZFS mirror (`tank`), 12 TB usable with a full second copy. CMR, rated for 24/7 NAS use, and quieter than IronWolf, which matters for a box living in a drawer.

| Option | Model | Pick it if | Trade-off |
| ------ | ----- | ---------- | --------- |
| **WD Red Plus 12 TB** (pick) | WD120EFBX | want it quiet and cool | usually a little more per TB |
| Seagate IronWolf 12 TB | ST12000VN0008 | it's on sale | slightly louder seeks |
| Seagate Exos 12 TB (recertified) | ST12000NM0008 | lowest cost per TB | loud, recertified |

also needed:
- 2 × 90° angled SATA data cables (SSUPD recommends angled cables for HDDs in this case)
- a SATA power cable for the modular SFX PSU

buying notes:
- buy the two drives from different sellers/orders so they're less likely to fail together
- check price per TB on the day (~$35–40/TB new for Red Plus right now)
- count the SATA ports on the ITX board and check if they point up or sideways before ordering
