# DELTA ARM64 V5 model acceptance

A serial console in a disposable, unprivileged user session identified the
guest as `aarch64` with the root mounted from `/dev/vda1` (ext4). QEMU used
UEFI and the `virt,gic-version=3` machine under TCG with four max-model virtual
CPUs and 4096 MiB RAM. The system disk was a writable QCOW2 child of the
verified release disk. A read-only QA ISO supplied the synthetic test scripts.

| Input | SHA-256 |
| --- | --- |
| `neinos-delta-arm64-v5.qcow2` | `da1b1757ea0ac4b63e4ab7ae1bc890c260fef26f919548d6e8da528a1625c05e` |
| Guest `/usr/bin/neinosd` | `f4a35ef1b96d0a2512258cecd5019b3662be2163bbde5d050b1ef42517c1aa5b` |
| `integration/agent_smoke.py` | `7ecdbeddef7c0e3b600fed0da35cf44bcfb469d6426d8ca27733396ead1f6423` |
| `qwen2.5-0.5b-instruct-q4_k_m.gguf` | `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db` |
| Host llama-server executable | `08d12b5c2d1deb5d8c4d7960109deb6c6f39907c7d8ce3dd6dc0886dbe9f9ef1` |

The x86-64 host ran llama.cpp b13077 (`9b2d8001a`) without GPU offload,
using alias `qwen2.5`, an 8192-token context, two threads, and one slot.
The server listened at host loopback port 11434. In this disposable VM only,
QEMU SLIRP used `restrict=on,ipv6=off` with one TCP guest forward from
`10.0.2.100:11434` to that fixed host-local listener. The guest had no default
IPv4 route. The test relay listened on guest `127.0.0.1:11434` and
`/v1/models` returned `qwen2.5`.

The unchanged smoke script started the exact packaged binary directly under
the unprivileged user with a temporary project and private Unix socket. It
used the model through the daemon's normal loopback provider API. Host
inference and guest broker execution were exercised. Native ARM64 inference
performance and the graphical service's input path require separate tests.

The interactive shell had umask `0002`. Initially that created group-writable
source fixtures, which the broker excluded from its document catalog. The
successful retry used the existing test's normal private-file permissions
under a user-owned ext4 directory on the same guest.

```sh
umask 077
mkdir -m 700 -p "$HOME/DeltaModelQA"
export TMPDIR="$HOME/DeltaModelQA"
python3 -u /tmp/neinos-model-qa/agent_smoke.py --daemon /usr/bin/neinosd --model qwen2.5
```

[Guest output](arm64-v5-model.stdout) records exit status 0 and 18.400
seconds of guest wall time for this run with host inference. The smoke
asserted at least three model calls, source paths for both synthetic
documents, no preapproval write, no publication with a wrong token, one
successful exact approval, and refusal to reuse it. Subsequent scenarios
checked stale inputs, concurrent file creation, revocation, and persistence
of a successful receipt across a daemon restart.
