# DiskWatch

A Docker-based dashboard for monitoring local and USB disks on Debian 13. It displays capacity, mounted filesystem usage, SMART health, temperature, alerts, and temperature history.

## Architecture

A Python collector runs on the host every minute using a systemd timer. It reads `lsblk`, `smartctl`, and filesystem statistics, then writes a JSON snapshot atomically. The container reads the snapshot through a read-only mount and stores SQLite history in `data/history`. The container does not need direct disk access. The collector runs as root to read SMART data.

## Debian 13 installation

Install Docker Engine and the Docker Compose plugin on the server. Install the collector dependencies:

```sh
sudo apt update
sudo apt install python3 util-linux smartmontools git
```

Clone the repository into a local folder of your choice, such as `~/disk_mgmt`:

```sh
git clone https://github.com/xtrymind/disk_mgmt.git
cd disk_mgmt
bash deploy/install.sh
sudo docker compose up -d --build
```

The project can reside in any local folder. The installer uses its absolute path for the systemd service and creates `data/collector` and `data/history` inside it. It installs the service and timer definitions in `/etc/systemd/system`. If you move the project, rerun the installer from its new location.

Open `http://127.0.0.1:8092` on the server. From a PC on the same network, open `http://SERVER_IP:8092`, for example `http://192.168.1.50:8092` if that is the server's address. Port 8092 is published on all host interfaces. The dashboard has no built-in authentication, so use it only on a trusted network and avoid internet exposure.

If the dashboard is not accessible from the PC, verify the server IP, that the PC can reach the server, and that the container is running with `sudo docker compose ps`. Also check whether port 8092 is reachable from the PC's network.

After updating the code, rebuild the container with `sudo docker compose up -d --build`.

## Configuration

Edit the variables in `compose.yaml`, then run `sudo docker compose up -d`.

| Variable | Default | Description |
| --- | --- | --- |
| TEMP_LIMIT | 55 | Temperature threshold in °C |
| USAGE_LIMIT | 90 | Filesystem usage threshold in percent |
| STALE_SECONDS | 180 | Maximum snapshot age before an alert |
| RETENTION_DAYS | 30 | Snapshot retention period |

The chart retrieves up to the last 1,440 snapshots. Charts use device names such as `/dev/sdb`, which can change when USB disks are unplugged or the server reboots. Alerts appear on the dashboard. External notifications are not sent.

## Checks and troubleshooting

```sh
sudo systemctl status diskwatch-collect.timer
sudo journalctl -u diskwatch-collect.service -n 50
sudo cat data/collector/snapshot.json
sudo docker compose logs --tail=50
sudo smartctl --scan
```

Some USB adapters do not pass through SMART data. The dashboard displays available data and marks unavailable SMART data accordingly. Support depends on the USB bridge and disk type. The collector uses `--nocheck=standby` to avoid waking disks that report standby mode. Filesystem capacity is available only for active mounts readable by the host. Unmounted disks are still listed.

The dashboard displays warning reasons from the SMART exit status and attributes reporting failures. Error or self-test logs may contain old records even when current health passes. To inspect the original details for a disk, run `sudo smartctl -a /dev/sdb` on the host using the appropriate device name.

After pulling updates, run `sudo systemctl start diskwatch-collect.service` and `sudo docker compose up -d --build` from the project folder to refresh the snapshot and dashboard.

To stop the dashboard, use `sudo docker compose down`. To stop collection, use `sudo systemctl disable --now diskwatch-collect.timer`. History remains in `data/history` when Compose stops.

## Development

```sh
python3 -m unittest discover -s tests -v
```

Unit tests do not require Linux disks or Docker. Testing actual SMART data requires a server and a compatible adapter.
