# Security policy

## Supported versions

Only the latest release candidate (`version.txt`) receives fixes.

## Reporting a vulnerability

Open a **private** security advisory on GitHub (Security → Report a vulnerability) rather
than a public issue for anything that could harm users, for example:

- memory-safety bugs in the launcher, updater, installer or network stack that a remote
  peer could trigger;
- vulnerabilities in `wzmnet.c` (LAN discovery, password proof, packet handling);
- unintended writes outside the game folder (`fs/`, `output/`), arbitrary file overwrite
  through crafted content archives, or privilege issues.

Please include the version (`version.txt`), platform, and a minimal description or proof
of concept that does **not** contain game binaries.

## Out of scope

- Anything that requires modifying or redistributing copyrighted game code/data.
- Cheating or anti-cheat evasion in the original game's online services (the service is
  retired; this project is for private/offline use and trusted LAN play).
- Denial of service against your own machine by running the game with absurd settings.

## Handling

Reports are acknowledged within a few days. Fixes are released in the next candidate with
credit unless you prefer to remain anonymous.
