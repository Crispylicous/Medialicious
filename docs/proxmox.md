# Install on Proxmox

One command, pasted into the Proxmox shell, creates a Debian VM and installs the media server inside it.

**What it does on your Proxmox host:** it creates that one VM. It installs nothing on the host and doesn't touch your other VMs and containers.

## Before you start
- Proxmox VE 8 or newer on an Intel or AMD machine, with internet.
- Free on the host: 4 GB of memory or more, and 100 GB of storage or more.
- Your VPN's WireGuard file and a Tailscale account, if you want those: see step 2 of [First-time setup](first-time-setup.md#2-get-your-accounts-ready).

## 1. Paste the command
In the Proxmox web page click your **node** (the server's name on the left), then **Shell**. Paste this and press Enter:
```
bash -c "$(curl -fsSL https://github.com/Crispylicous/Medialicious/releases/latest/download/proxmox.sh)"
```

## 2. Questions about the VM
Every question explains itself and has a recommendation. Enter takes the answer in brackets.

| It asks | Answer |
|---|---|
| Name, VM number | Enter |
| Which storage | Where the VM's disk goes. The list shows how much is free |
| Disk size in GB | Room for the system **and** your movies, unless those go on another disk or a NAS. You can make it bigger later, not smaller |
| Memory in GB | 4 or more; 6 is comfortable |
| Processor cores | Enter |
| Network, VLAN | Enter, unless you know you need something else |
| Password | A password for the VM's own login (user `admin`). You need it for the VM's **Console** page |

It then downloads Debian, checks the download, and starts the VM. That takes a few minutes.

## 3. Questions about the media server
The normal installer now runs inside the VM, in the same window. The questions are explained in
[First-time setup, step 4](first-time-setup.md#4-answer-the-questions), and what comes after in [step 5](first-time-setup.md#5-when-it-says-all-done).

Keep the window open until it says it is done. If the window closes, the VM stays: go to the VM's **Console**, log in as `admin` and run
```
sudo bash -c "$(curl -fsSL https://github.com/Crispylicous/Medialicious/releases/latest/download/install.sh)"
```

## Two different passwords
- **The VM's login** (user `admin`, the password you chose): only for the VM's Console page and `sudo`.
- **The apps** (user `admin`, the password shown at the end): Jellyfin, Seerr, the control page and the rest.

## Afterwards
**Backups.** In Proxmox: **Datacenter > Backup > Add**, choose this VM. If all your movies are on its disk, the backups get big. A separate
disk for movies (below) can be left out: untick **Backup** on that disk.

**Update.** In the VM's Console: `sudo media-update`.

**Change something** (add a VPN, Tailscale or Claude). In the VM's Console, run the install command from step 3 again.

**Make the disk bigger.** In Proxmox: the VM > **Hardware** > the hard disk > **Disk Action > Resize**. Then in the VM's Console:
```
sudo growpart /dev/sda 1 && sudo resize2fs /dev/sda1
```

**Put movies on their own disk.** In Proxmox: the VM > **Hardware** > **Add > Hard Disk**. In the VM's Console, run `lsblk` and find the
new disk by its size: it has no lines under it, and is usually `sdb`. The next command **erases** the disk you name, so check it twice:
```
sudo mkfs.ext4 -L media /dev/sdb
sudo mkdir -p /mnt/media
echo 'LABEL=media /mnt/media ext4 defaults,nofail 0 2' | sudo tee -a /etc/fstab
sudo systemctl daemon-reload && sudo mount /mnt/media
```
Then run the install command again and enter `/mnt/media` as the folder for movies and shows. Already have movies? Copy the old media folder there first.

**Graphics card.** Passing a card through to the VM is a Proxmox setting (**Hardware > Add > PCI Device**) and depends on your machine.
Once the VM has it, run the install command again, then turn it on in Jellyfin: **Dashboard > Playback > Transcoding**.

**Start over or remove it.** Shut the VM down, then **More > Remove**. This deletes the VM with everything on its disks, movies included.

## If it stops
| It says | Do this |
|---|---|
| virtualization is switched off | Turn on *VT-x* (Intel) or *SVM* (AMD) in the machine's BIOS |
| no storage can hold VM disks | **Datacenter > Storage**, edit one and add *Disk image* to its content |
| the VM didn't report an address | The network you chose must give out addresses (DHCP) and have internet. Check the network and VLAN answers |
| this host can't reach the VM | Often a VLAN. Use the VM's Console, as described in step 3 |
| the installer stopped before the end | Run the install command in the VM's Console. It continues where it stopped |

Prefer to make the VM yourself? Any VM with Debian 12/13 or Ubuntu 22.04/24.04/26.04 works: use the normal command in it.
Use a VM, not a container: that is what this is tested with.
