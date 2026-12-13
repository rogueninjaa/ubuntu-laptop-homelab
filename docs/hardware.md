# Building the server

I replaced the laptop’s hard drive with an HDD from another used laptop and set up Ubuntu on it. I keep the server near the air conditioner in the living room, where I can plug it directly into the ISP router.

| Component | My setup |
| --- | --- |
| Laptop family | HP Laptop 15-da0xxx |
| Operating system | Ubuntu 26.04.1 LTS |
| CPU | Intel Celeron N4000 with 2 cores and 2 threads. Base frequency is 1.10 GHz, with burst speeds up to 2.60 GHz. [Intel processor specifications](https://www.intel.com/content/www/us/en/products/sku/128988/intel-celeron-processor-n4000-4m-cache-up-to-2-60-ghz/specifications.html) |
| Installed RAM | One 4 GB DDR4 module, rated and configured at 2400 MT/s. The November inventory reported 3.3 GiB usable. |
| RAM upgrade | HP specifies one physical memory slot and an 8 GB maximum for the Celeron version. To reach 8 GB, replace the existing module with one 8 GB DDR4-2400 laptop SO-DIMM. The firmware also lists an empty slot, which conflicts with HP’s board specification. [HP service guide, Memory](https://kaas.hpcloud.hp.com/pdf-public/pdf_12438675_en-US-1.pdf#page=12) |
| Storage | Hitachi Travelstar Z7K320 (`HTS723225A7A364`), 250 GB (232.9 GiB), 7,200 RPM, SATA 3 Gbit/s, ext4 root filesystem. [Drive specifications](https://documents.westerndigital.com/content/dam/doc-library/en_us/assets/public/western-digital/product/hgst/travelstar-z7k-series/data-sheet-travelstar-z7k320.pdf#page=2) |
| Docker | The engine was running during the audit. I don’t currently run any applications in Docker. |
| Host firewall | I haven’t intentionally configured a host firewall. The collector lacked permission to verify UFW’s state. |

## HDD read speed

On 13 December 2026, I ran `sudo hdparm -t --direct /dev/sda` twice on the server. The two sequential reads measured **89.31 MB/s** and **89.01 MB/s**, averaging **89.16 MB/s** in the units reported by hdparm. Each run lasted about three seconds and bypassed the operating system’s page cache.

This gives me a local baseline for [large file transfers over Samba](networking.md). Write speed, random access and end-to-end transfer rates are still unmeasured.

## Upgrade plans

As of 5 December 2026, I plan to buy an SSD that I can later reuse in another server and defer the RAM upgrade. I want a more capable computer for my main server as my experiments grow, with space for high-capacity 3.5-inch hard drives. Once I have that machine, I plan to keep this laptop as an additional node. Its future role is still to be decided.

The empty slot in firmware is a good reason to check the board specification before buying memory. The recovered drive makes [disk checks](operations/disk-health.md) and a tested backup my first priorities.

[Home](../README.md)
