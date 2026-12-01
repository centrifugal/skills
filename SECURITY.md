# Security policy

- **A vulnerability in Centrifugo itself** (the server, Centrifugo PRO or an SDK): report it privately with
  "Report a vulnerability" in the [Security tab of the Centrifugo repository](https://github.com/centrifugal/centrifugo/security),
  as its [security policy](https://github.com/centrifugal/centrifugo/blob/master/SECURITY.md) describes.
- **A problem in this repository's scripts** (`install.sh`, `skills/*/scripts/`, `tools/`, `evals/`): report it
  privately with "Report a vulnerability" in the [Security tab of this repository](https://github.com/centrifugal/skills/security).

Please do not open public issues for security problems.

A skill that tells an agent to do something insecure (for example, to disable origin checks or put secrets in a
client) is a security problem too: report it the same way.
