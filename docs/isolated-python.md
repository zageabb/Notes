# Phase 8B — Isolated Python preview runner

**Default: disabled.** The Phase 8A bounded Python interpreter remains available.
There are no new dependencies, storage migrations, CI image changes, or UDA
configuration changes. This phase implements the optional runtime integration;
real rootless Podman host acceptance is mandatory before enabling it.

## Design and trust boundary

The server takes a snapshot of up to 12 selected saved documents and the
chosen destination, closes the read transaction, and invokes local rootless
Podman using a fixed executable and command. Only UTF-8 script source and
selected document IDs, titles and bodies are sent through stdin. The image
must already exist locally and be explicitly approved by its immutable image
ID. No pull, build, package install, container socket, bind mount, production
database, attachments, external document data, or inherited app credentials
are provided.

The trusted bootstrap is launched with Python's isolated-mode flags and
verifies non-root UID/GID, no additional privileges, no effective capabilities,
seccomp, private cgroup limits, no external interfaces, read-only root and
expected mount targets, and a bounded scratch filesystem before executing the
script. Podman uses a rootless namespace that excludes the service account ID,
no network, private PID/IPC/UTS/cgroups, dropped capabilities, read-only
image, no image volumes, disabled health checks and automatic host mounts
(empty rootless mounts.conf), an empty hooks directory, minimal engine
configuration and explicit environment. The approved image, host kernel,
Podman/OCI runtime and service administrator are trusted. This is
defense in depth, not a claim of perfect isolation; keep the host patched and
reject incompatible hosts. Strict runtime checks may reject otherwise
functional Podman installations.

Limits: 256 MiB memory, zero swap, half CPU quota, 32 processes, 16 MiB
temporary filesystem, 64 open descriptors; a 20-second container time limit,
25-second host run deadline, and 1 MiB combined stdout/stderr. One preview
per Notes instance; rootless cgroup v2 CPU/memory/pids delegation and seccomp
must be confirmed. Timeout and output overflow terminate the host client
and trigger exact-name force removal. Independent container timeout and
auto-removal are also configured; cleanup failure blocks later isolated
runs until an administrator investigates. Diagnostic stderr is bounded and
discarded, not persisted; errors show generic failure or script line numbers.
Scratch files are temporary. Phase 8D can return selected file bytes through the [file SDK](generated-files.md). No host mount is added.

Everything returned by the container is untrusted JSON. The server validates
it against the existing plan protocol and scoped identities, then persists the
immutable proposal with the runtime, approved image ID and source SHA-256.
Only the user's separate digest approval writes documents; the script is not
rerun at apply. All existing conflict checks, revision recovery, atomic apply
and conditional undo remain intact.

## SDK

Use **Review → Python Script Studio → Execution runtime → Isolated Python**,
available only when configured for an authenticated and provisioned private
UDA owner workspace. The displayed configuration status is not a runtime
health guarantee; the runner checks containment on every preview.

Available functions are the bounded SDK's `create(title, content)` and
`update(id, title=..., content=..., move=True)`, plus:

- `merge(source_ids, title, content)`: create a new document from at least two
  selected originals.
- `split(source_id, title, content)`: create one split part; submit at least
  two parts per source in the same plan.

Merge/split preserve originals. No delete, section restructuring or existing attachment copying via this runtime. Standard Python syntax, functions, imports and
libraries preinstalled in the approved image are available. For example:

```python
import re

for doc in documents:
    body = re.sub(r"[ \t]+\n", "\n", doc["content"])
    if body != doc["content"]:
        update(doc["id"], content=body)
```

Select a destination for created or moved documents. Existing script limit
12,000 characters and plan limits (20 operations, 24k chars per output,
120k combined) apply. AI drafting still targets the bounded SDK; review
any AI-produced code before separately consenting to an isolated preview.
Phase 8C adds a [server-side script catalogue](script-library.md). Phase 8D adds the [generated file SDK](generated-files.md).

## Independent acceptance (do not enable yet)

The CI container does not need Podman. Run this on the intended **Notes**
non-root service account, not root, not a separate ForgeBridge account.
The administrator must provision a patched local Podman version supporting
the fixed flags, a private /run/user/UID session, rootless subordinate UID/GID
mappings and delegated cgroup v2 cpu/memory/pids controllers. Its
`~/.config/containers/mounts.conf` must be an empty non-symlink regular file
owned by that account, not writable by group/others. Do not overwrite existing
configuration just to satisfy the check; inspect it and use a dedicated
service account if necessary. Do not change the ForgeBridge approved image.

Review an already-local Python 3 image with `/usr/local/bin/python` and no
secrets, unexpected entrypoint code or host integrations. Resolve the immutable
local image ID:

```bash
podman image inspect --format '{{.Id}}' YOUR_APPROVED_LOCAL_PYTHON_IMAGE
```

From a separate source checkout with the existing Notes Python dependencies:

```bash
python scripts/test-isolated-runner.py --image sha256:YOUR_FULL_IMAGE_ID
```

This acceptance uses **synthetic data only**, a temporary Flask instance
(no Notes database), and checks real containment, import, scratch isolation,
unselected-document rejection, output limit, timeout and cleanup. It does
not enable the web runtime. Inspect results and obtain explicit production
configuration approval before setting (in the Notes service environment,
not the CI worker):

```dotenv
NOTES_SCRIPT_RUNNER_ENABLED=1
NOTES_SCRIPT_RUNNER_IMAGE=sha256:YOUR_FULL_IMAGE_ID
```

Keep UDA owner authentication and private workspace provisioning active.
Do not enable multiuser. Verify the UI and approved plan apply/undo against
a recovered test library before production. Disable by setting
`NOTES_SCRIPT_RUNNER_ENABLED=0` (or removing it) and restarting Notes using
the normal approved deployment procedure. If cleanup failed, check for any
`notes-script-*` containers under the intended service account; stop/remove
only verified orphaned Notes runner containers, then remove the
`isolated-script-runner.blocked` marker from the actual Notes instance
directory after investigation. No data migration or rollback is needed.

## References

- [Podman run options](https://docs.podman.io/en/latest/markdown/podman-run.1.html)
- [Podman host information](https://docs.podman.io/en/latest/markdown/podman-info.1.html)
- [Automatic mounts configuration](https://github.com/containers/common/blob/main/docs/containers-mounts.conf.5.md)
