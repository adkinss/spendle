# Spendle

Spendle is a private money tracker for a household, running on a computer you own. It answers three
questions: **where did our money go**, **where is it going**, and **what could we save**.

Your data stays on your computer. It leaves only if a member connects a bank account, or turns on
the optional AI summaries, which are off until then. There is no Spendle account to create.

## What you need

Docker, and nothing else. Spendle, its database, its background jobs and its website all run inside
Docker containers.

If Docker is not installed, follow [INSTALL.md](INSTALL.md) first. It covers Windows, macOS, Ubuntu,
Fedora and Arch-based Linux.

## Starting Spendle for the first time

If you have `make`:

```
git clone https://github.com/adkinss/spendle.git
cd spendle
make setup
```

`make setup` copies the settings file, makes your two secret keys, asks for your household's time
zone and port, then builds Spendle and starts it.

If you do not have `make`, do these five steps instead.

**1. Download Spendle.**

```
git clone https://github.com/adkinss/spendle.git
cd spendle
```

Or download the ZIP from the same address, unzip it, and open a terminal in that folder.

**2. Make the settings file.**

```
cp .env.example .env
```

**3. Set the two secrets.** Open `.env` in a text editor. `SESSION_SECRET` and `ENCRYPTION_KEY` start
as the same placeholder in every copy of Spendle, so replace them with random strings of your own.
`openssl` makes them:

```
openssl rand -base64 48     # into SESSION_SECRET
openssl rand -base64 32     # into ENCRYPTION_KEY
```

On Windows, this PowerShell does the same:

```powershell
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$bytes = New-Object byte[] 48; $rng.GetBytes($bytes); [Convert]::ToBase64String($bytes)
$bytes = New-Object byte[] 32; $rng.GetBytes($bytes); [Convert]::ToBase64String($bytes)
```

**4. Start it.**

```
docker compose --profile app up -d
```

The first start builds Spendle and downloads its database and web server, so it takes a few minutes.
Later starts take seconds.

**5. Open it.** Go to **http://localhost:8080**. Spendle opens on **Set up your household**, and
filling it in makes you the household's Owner.

Other devices on your network cannot reach Spendle unless you ask them to. `docs/operations.md`
explains how.

## The settings file

`.env` holds everything Spendle reads when it starts. Usually you change nothing beyond the two
secrets above. Three settings are worth knowing:

- **`DEFAULT_TIME_ZONE`** is your household's time zone, which decides how a month is split up. The
  default is `America/Chicago`. Write it the long way round, such as `America/New_York` or
  `Europe/London`.
- **`APP_PORT`** is the port Spendle opens on, 8080 by default. If something else uses that port,
  change it here and change `APP_BASE_URL` to the same number.
- **`ENCRYPTION_KEY`** should be kept somewhere other than this computer. It is the only thing that
  can unlock a saved bank connection, and losing it means connecting each bank again. A password
  manager is a good place to keep it.

Leave the rest of the file alone, including the database password. Its value is set when the
database is first created.

## Everyday commands

Run these from the Spendle folder. Both forms do the same thing; `make` just types less.

| What you want | Command | With `make` |
|---|---|---|
| Start Spendle | `docker compose --profile app up -d` | `make up` |
| Stop it | `docker compose --profile app down` | `make down` |
| See whether it is running | `docker compose --profile app ps` | `make ps` |
| Open it | http://localhost:8080 | `make open` |
| Watch what it is doing | `docker compose --profile app logs -f api worker` | `make logs` |
| Take a backup | `docker compose --profile app exec worker spendle backup` | `make backup` |

## Updating

Take a backup first (`make backup`), then:

```
cd spendle
git pull
make rebuild
```

Without `make`:

```
git pull
docker compose --profile app build --pull
docker compose --profile app run --rm migrate
docker compose --profile app up -d
```

The middle step updates the database's structure. A new version of Spendle will not start without
it, and it is safe to run again. Your data is kept. Spendle cannot go back to an older version;
going back means restoring a backup taken before the update, which `docs/operations.md` describes.

## Your data and backups

Your household's data lives in Docker's storage in a volume called `postgres-data`, and the daily
backups in one called `backups`. `docker compose --profile app down` keeps both. `docker compose
--profile app down -v` deletes them without asking (`make down-v` asks first).

Spendle takes a backup once a day and keeps the last fourteen. Those backups sit on the same
computer as the data, so copy one somewhere else now and then, along with your `.env`.

## For developers

`PLAN.md` describes how Spendle is built, and `docs/operations.md` describes how it is run.

