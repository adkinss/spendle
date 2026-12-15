# HTTPS by default on a desktop install, without a harder setup

**Drafted on 2026-12-15, awaiting the user's approval.** `OPS-R04` and `OPS-R05` restated, `OPS-R40` to
`OPS-R43` and `OPS-S33` to `OPS-S37` added. No other spec moves. This is phase 26 of `PLAN.md` (D72).

---

## 1. The request

The user's words of 2026-12-15: *"The app only runs on HTTP today and will need to have HTTPS support
added. It only runs inside the household on my desktop, and I have no intention of running it on an
Internet connect host. I also want this to be easy for other people to set up on their desktops in their
homes without overly complicating the initial setup."*

Today the `web` service listens on `127.0.0.1:${APP_PORT:-8080}` over plain HTTP (`OPS-R04`), and the
documentation says how to put a reverse proxy in front for HTTPS. A household that wants HTTPS must set
up that proxy itself. That is the "overly complicated" setup the request rules out.

**Plaid does not need this change.** Plaid's own quickstart says that "redirect URIs are only needed for
mobile clients" (`docs/research/plaid.md` section 5), so a desktop browser links banks over
`http://localhost`. This change stands on its own, and phase 27 (Plaid) does not wait for it.

---

## 2. The behaviour

1. **HTTPS is on by default.** `web` serves `https://localhost:${APP_HTTPS_PORT:-8443}` and keeps
   `http://localhost:${APP_PORT:-8080}`. The HTTP port answers every request with a `308` redirect to the
   same path on the HTTPS port, except `/healthz` and `/readyz`, which keep answering on HTTP so that the
   runbook's `curl` and the Compose health check stay the same. Both ports stay on the loopback address
   only (`OPS-R04`).
2. **The certificate makes itself, once, with nothing to install.** On the first start, a one-shot `certs`
   service makes a private certificate authority for this install and a server certificate signed by it
   for `localhost`, `127.0.0.1` and `::1`. It uses Python's `cryptography` package, which the backend
   image already holds (`PLAN.md` section 2). The two go into a Docker volume, `certs`. A later start
   finds them and changes nothing. The server certificate is valid for 825 days. When fewer than 30 days
   remain, the next start makes a new one, signed by the same authority, so a browser that trusts the
   authority keeps trusting the install.
3. **The private key of the authority never leaves the volume**, and only the `web` service can read the
   server's key. Neither key is in the repository, in an image or in a log line.
4. **A household's own certificate wins.** When `TLS_CERT_FILE` and `TLS_KEY_FILE` name files (for
   example, ones that `mkcert` made), `web` serves those and the `certs` service makes nothing. One
   without the other stops the start, naming both settings (`OPS-R02`).
5. **Trusting it is one step, and it is optional.** Until the authority is trusted, the browser shows its
   warning once per browser. `make trust-certificate` copies the authority's public certificate to
   `./spendle-local-ca.crt`, and `INSTALL.md` says, for each system it already covers (Windows, macOS,
   Ubuntu, Fedora, Arch), how to trust that one file. Spendle installs nothing on the host itself
   (`OPS-R01`).
6. **Everything that names the address follows it.** `APP_BASE_URL` defaults to
   `https://localhost:8443`, so invitation and reset links use HTTPS. The session cookie becomes `Secure`
   because the request now arrives over HTTPS. `IDN-R39` already says this, so it needs no change.
   `docker/nginx.conf` already passes `X-Forwarded-Proto`.
7. **An install that wants plain HTTP can keep it.** `TLS_MODE=off` keeps today's behaviour exactly: one
   HTTP port, no redirect, no `certs` service. The runbook says that this is for a household that puts its
   own proxy in front.
8. **Strict-Transport-Security is not sent.** A self-signed install that later changes its port or turns
   TLS off must not lock its own browser out. This is a choice for the review (section 5).

---

## 3. The requirements, as they would read in `specs/009-operations.md`

- **OPS-R04** *(restated)* By default the instance SHALL listen on the loopback address only, SHALL serve
  HTTPS on `APP_HTTPS_PORT`, and SHALL answer plain HTTP on `APP_PORT` with a redirect to the same path
  over HTTPS, except the two health checks (`OPS-R09`). The documentation SHALL explain how to put the
  instance behind a reverse proxy of the household's own instead.
- **OPS-R05** *(restated)* The documentation SHALL state that a deployment reachable from the internet
  needs a certificate that a public authority signs. It SHALL also state that Spendle sets its session
  cookie `Secure` only when the request arrives over HTTPS (`IDN-R39`), which is every request by default.
- **OPS-R40** On its first start, an instance with no certificate of its own SHALL make a certificate
  authority of its own and a server certificate that the authority signs for `localhost`, `127.0.0.1` and
  `::1`. It SHALL keep both in a volume, and SHALL make neither again while the server certificate has 30
  days or more left. With less, it SHALL make a new server certificate signed by the same authority. No
  private key SHALL be written to a log, an image or the repository.
- **OPS-R41** When `TLS_CERT_FILE` and `TLS_KEY_FILE` are both set, the instance SHALL serve that
  certificate and SHALL make none. One without the other, a file that cannot be read, or a key that does
  not match the certificate SHALL stop the start with a message naming the setting (`OPS-R02`).
- **OPS-R42** `TLS_MODE` SHALL be `on` (the default) or `off`. With `off`, the instance SHALL serve plain
  HTTP on `APP_PORT` alone, as it did before this rule, and SHALL make no certificate. Any other value
  SHALL stop the start, naming the setting.
- **OPS-R43** The documentation SHALL say, for each system that `INSTALL.md` covers, how to trust the
  instance's own authority. `make trust-certificate` SHALL write that authority's public certificate,
  and nothing private, to the checkout.

### The scenarios

- **OPS-S33** *(R04, R40)* GIVEN a clean volume, WHEN the stack starts, THEN `https://localhost:8443/`
  answers with a certificate for `localhost` signed by the install's own authority, and
  `http://localhost:8080/accounts` answers `308` to `https://localhost:8443/accounts`, while
  `http://localhost:8080/readyz` answers the check itself.
- **OPS-S34** *(R40)* GIVEN a volume with a certificate that has 400 days left, WHEN the stack starts
  again, THEN the certificate and the authority are unchanged; and GIVEN one with 10 days left, THEN a new
  server certificate is made, signed by the same authority.
- **OPS-S35** *(R41)* GIVEN `TLS_CERT_FILE` set and `TLS_KEY_FILE` not, WHEN the stack starts, THEN it
  stops naming both settings; and GIVEN both set to a matching pair, THEN that certificate is served and
  the volume holds none of the install's own.
- **OPS-S36** *(R42)* GIVEN `TLS_MODE=off`, WHEN the stack starts, THEN `http://localhost:8080/` answers
  the application, no redirect is sent, and no certificate is made; and GIVEN `TLS_MODE=maybe`, THEN the
  start stops naming `TLS_MODE`.
- **OPS-S37** *(R43, R05)* GIVEN the repository, WHEN `INSTALL.md` and `docs/operations.md` are read, THEN
  each covered system has its trust step, the internet rule is stated, and `make trust-certificate` writes
  a file that holds a certificate and no private key.


---

## 4. What the change touches

- **Compose:** a `certs` one-shot service (the backend image, `python -m spendle.entrypoints.cli
  certificates`), a `certs` volume mounted read-only into `web`, the second port, and `TLS_MODE`,
  `TLS_CERT_FILE`, `TLS_KEY_FILE` and `APP_HTTPS_PORT` passed where they are read.
- **`docker/nginx.conf`:** a TLS server block on 8443 and the redirect block on 8080, with the four
  headers of `OPS-R39` unchanged. The container chooses the HTTP-only form for `TLS_MODE=off` when it
  starts.
- **Backend:** one CLI command and its module under `spendle.operations` that makes and renews the two
  certificates, with no new dependency.
- **`.env.example`:** the four settings, each with its purpose and a dummy value (`OPS-R03`), and
  `APP_BASE_URL` moved to `https://localhost:8443`.
- **`Makefile`:** `trust-certificate`, and `open` follows `APP_BASE_URL`.
- **Docs:** `INSTALL.md`, `README.md` and `docs/operations.md`, with the addresses moved and the trust
  steps added.
- **Tests:** unit tests of the certificate module (made, kept, renewed, the names it covers, no key in its
  output); `test_compose.py` and `test_operations_docs.py` for the settings and the documents; and the
  operations tests (`scripts/test-ops.sh`) for the redirect and the served certificate.
- **Pins:** five scenarios arrive (`OPS-S33` to `S37`), so the scenario count moves **547 → 552** and `OPS`
  moves by five.

**No UI changes, so no mock is needed** (`.clinerules` section 7 covers screens). Every page keeps its
look, and only its address changes.

---

## 5. The choices this draft makes, each one the review may move

1. **Port 8443 beside 8080, not 443.** A desktop often has nothing on 443, but binding it can need
   elevated rights on Linux and macOS. 8443 needs none.
2. **An authority of the install's own, not one self-signed certificate.** Trust in one authority survives
   every renewal. A bare self-signed certificate would need a new trust step at each renewal.
3. **No `Strict-Transport-Security`.** See section 2, item 8.
4. **The health checks stay on HTTP**, so the runbook's `curl` lines and the Compose health check need no
   `-k` flag.
5. **`TLS_MODE` defaults to `on` for a new install and for an upgrade.** An upgraded install's bookmarks of
   `http://localhost:8080` keep working through the redirect.

---

## 6. The slices this lands in, once approved

1. **26.1** this amendment applied to `009`, with the pins moved (547 → 552).
2. **26.2** the certificate module and its CLI command, RED first (`OPS-S34`, the unit half of `OPS-S35`).
3. **26.3** Compose, nginx, the settings and the redirect, RED first (`OPS-S33`, `OPS-S35`, `OPS-S36`).
4. **26.4** the documents and `make trust-certificate` (`OPS-S37`), and the whole battery
   (`scripts/check.sh`).

