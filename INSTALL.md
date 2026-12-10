# Installing Spendle

Spendle is a money tracker for a household that runs on a computer you own. It runs inside Docker,
a free program that keeps everything it needs together, so nothing else is installed on your
computer.

This page installs Docker and Git, which is everything Spendle needs before you can start it. It
covers Windows, macOS, Ubuntu, Fedora and Arch-based Linux such as CachyOS. Once you are done here,
[README.md](README.md) shows you how to download Spendle itself and start it.

## What you will need

- A computer with an internet connection.
- 8 GB of memory and 5 GB of free disk space.
- Permission to install software: an administrator password on Windows or macOS, or `sudo` on Linux.

## Opening a terminal

You will paste a few commands, so you need a terminal window open:

- **Windows:** open the Start menu, type **PowerShell**, press Enter.
- **macOS:** open Finder, then Applications, then Utilities, then **Terminal**.
- **Linux:** open your terminal app, usually called Terminal or Konsole.

If a command asks for your password, type it and press Enter. The letters will not appear on screen.

## Windows 10 and 11

1. **Install Docker Desktop.** In PowerShell:

   ```
   winget install -e --id Docker.DockerDesktop
   ```

   If `winget` is not available, download the installer from
   https://www.docker.com/products/docker-desktop/ and run it.

2. **Start Docker Desktop** from the Start menu, and accept the prompts. Wait until the whale icon in
   the taskbar says *Docker Desktop is running*. It must be running whenever you use Spendle.

3. **Check that it works:**

   ```
   docker run hello-world
   ```

   A message beginning *Hello from Docker!* means you are ready.

4. **Install Git:**

   ```
   winget install -e --id Git.Git
   ```

   Then close PowerShell and open a new window, so it finds Git.

## macOS

1. **Install Docker Desktop.** Download the right one for your Mac:

   - Apple silicon (M1 or newer): https://desktop.docker.com/mac/main/arm64/Docker.dmg
   - Intel: https://desktop.docker.com/mac/main/amd64/Docker.dmg

   Not sure which you have? Open the Apple menu, then **About This Mac**. A recent Mac is Apple
   silicon.

2. **Open the downloaded `Docker.dmg`** and drag the whale into **Applications**.
3. **Start Docker Desktop** from Applications and accept the prompts. Wait for the whale in the menu
   bar to say *Docker Desktop is running*. It must be running whenever you use Spendle.
4. **Check that it works:**

   ```
   docker run hello-world
   ```

   A message beginning *Hello from Docker!* means you are ready.

5. **Install Git and `make` together.** In Terminal:

   ```
   git --version
   ```

   macOS will offer to install the developer tools. Click **Install** and wait.

## Linux

Install Docker for your distribution, then follow the four steps at the end, which are the same on
every Linux.

### Ubuntu (22.04 or newer)

```
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
```

If `curl` is missing: `sudo apt install -y curl`.

### Fedora

```
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
```

If `curl` is missing: `sudo dnf install -y curl`.

### CachyOS, Arch Linux and other Arch-based systems

```
sudo pacman -S --needed docker docker-compose docker-buildx
```

### Then, on every Linux

1. **Start Docker at boot, and let your account use it:**

   ```
   sudo systemctl enable --now docker
   sudo usermod -aG docker $USER
   ```

2. **Log out and back in.** The change above only takes effect after a new login.

3. **Check that it works:**

   ```
   docker run hello-world
   ```

   A message beginning *Hello from Docker!* means you are ready.

4. **Install Git:**

   ```
   sudo apt install -y git      # Ubuntu
   sudo dnf install -y git      # Fedora
   sudo pacman -S --needed git  # CachyOS and Arch
   ```

**Prefer Docker's own package repository?** The steps for Ubuntu and Fedora are at
https://docs.docker.com/engine/install/ubuntu/ and https://docs.docker.com/engine/install/fedora/.

## Checking that it works

Run these three commands. Each should print a version number, not an error:

```
docker version
docker compose version
docker buildx version
```

Then go to [README.md](README.md) to start Spendle.

If one of them says `permission denied`, you have not logged out and back in since adding yourself
to the `docker` group.

## Installing `make` (optional)

The README shows some short commands, such as `make setup`, that save typing. They need `make`:

- **Ubuntu:** `sudo apt install -y make`
- **Fedora:** `sudo dnf install -y make`
- **CachyOS and Arch:** `sudo pacman -S --needed make`
- **macOS:** already installed with the developer tools above

**Windows does not have `make`.** Use the plain commands in the README instead; they do the same
thing.

## If something goes wrong

**`docker: command not found`**
Docker is not installed, or your terminal was open before you installed it. Close it, open a new one,
and try again.

**`permission denied` while running Docker (Linux)**
You have not logged out and back in since adding yourself to the `docker` group.

**`Cannot connect to the Docker daemon`**
Docker is installed but not running. Start it: Docker Desktop on Windows and macOS, or
`sudo systemctl start docker` on Linux.

**Docker Desktop will not start on Windows**
This is usually virtualization. Switch it on in the computer's BIOS or UEFI settings, then restart.

**`port is already allocated`**
Port 8080 is already used by something else. Spendle can use another port; see the settings section
of the [README](README.md).

**Something else**
For running Spendle, see `docs/operations.md`. For Docker itself, see
https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/.
