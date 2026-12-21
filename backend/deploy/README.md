# SkillProof Linux Production Sandbox Hardening (gVisor `runsc`)

On Linux production hosts, enable gVisor (`runsc`) so untrusted developer code runs inside a user-space kernel rather than sharing the host Linux kernel.

## 1. Install gVisor (`runsc`)
Follow the official gVisor apt/binary installation for your Linux distribution, then copy `gvisor-daemon.json` to `/etc/docker/daemon.json` and restart Docker:
```bash
sudo cp gvisor-daemon.json /etc/docker/daemon.json
sudo systemctl restart docker
```

## 2. Configure SkillProof Environment
```bash
export SKILLPROOF_OCI_RUNTIME=runsc
export SKILLPROOF_REAL_EVAL=1
export SKILLPROOF_MAX_CONCURRENT_WORKSPACES=4
export SKILLPROOF_WORKSPACE_IDLE_TTL_MINUTES=30
```
