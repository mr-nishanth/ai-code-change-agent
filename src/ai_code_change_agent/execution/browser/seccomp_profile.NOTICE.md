# seccomp_profile.json

Verbatim copy of Playwright's Docker seccomp profile for **v1.64.1**
(https://raw.githubusercontent.com/microsoft/playwright/v1.64.1/utils/docker/seccomp_profile.json,
Apache-2.0, https://github.com/microsoft/playwright/blob/main/LICENSE). It is Docker's default profile plus
the user-namespace calls Chromium's sandbox needs (`clone`, `unshare`, `setns`); `chroot` stays conditional on
`CAP_SYS_CHROOT`, which is why the browser container adds exactly that capability (see
docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md). SHA-256 is pinned in `protocol.py` and checked by a test: update
both, and the image tag, together when Playwright is upgraded.
