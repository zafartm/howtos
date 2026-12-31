---
layout: post
title:  "How to keep an always-on, auto-reconnecting tunnel to a remote Kubernetes cluster"
description: "Keep an always-on, auto-reconnecting tunnel to a remote Kubernetes cluster: kubectl port-forward as a user-mode systemd service, kept alive by autossh."
categories: [kubernetes]
tags: [kubernetes, ssh, networking]
---

A `ClusterIP` service in a remote Kubernetes cluster is only reachable from inside the cluster network — no Ingress, no load balancer. This post builds an always-on path to it from your laptop: `kubectl port-forward` as a user-mode systemd service, kept alive over an autossh SSH tunnel.


## The problem

Suppose you have a Kubernetes cluster running on some remote server, and you want to reach a service
in that cluster from your local machine. In this example, the service is an MCP server running in
`ClusterIP` mode — no Ingress, no Gateway API, no load balancer. It is only reachable from inside
the cluster network.

The obvious tool for this is `kubectl port-forward`, but run by hand it dies whenever your terminal
closes or the network hiccups. The setup in this article makes the chain self-healing:

- `kubectl port-forward` runs as a **user-mode systemd service** on the machine with cluster access,
  so it is restarted automatically and survives reboots (`loginctl enable-linger`).
- An **SSH tunnel** to that machine is kept alive by **autossh**, which reconnects whenever the
  connection drops.

The end result is that the service is reachable on your laptop at a fixed local port, always reconnecting, without
you having to do anything.

The topology looks like this:

```mermaid
flowchart TD
    laptop["Your laptop<br/>127.0.0.1:9101"]
    subgraph bastion[Bastion host - has cluster access]
        pf["127.0.0.1:8080"]
    end
    subgraph cluster[Kubernetes cluster]
        svc["svc/some-cluster-ip-server<br/>(ClusterIP:8080)"]
    end
    laptop -- "autossh tunnel (9101:8080)" --> bastion
    bastion -- "kubectl port-forward (8080:8080)" --> cluster
```

## Step 1 - Run `kubectl port-forward` as a user-mode systemd service

On the machine that has access to the Kubernetes cluster (i.e. where `kubectl` works), create a
user-mode systemd unit:

> This example uses kubernetes-mcp-server running in a cluster-mcp-readonly namespace. Adapt 
> if you want to use some other service.

> To know how to setup a readonly MCP server for your Kubernetes cluster, follow this article;
> [How to install a read-only MCP server in Kubernetes cluster and connect OpenCode with it]({{ site.baseurl }}/2026/12/30/how-to-install-a-read-only-mcp-server-in-kubernetes-cluster-and-connect-opencode-with-it.html)

`~/.config/systemd/user/kubectl-pf-mcp.service`

```ini
[Unit]
Description=Kubectl Port Forward - MCP server

[Service]
ExecStart=/usr/bin/kubectl port-forward -n cluster-mcp-readonly svc/kubernetes-mcp-server 8080:8080
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
```

A few things worth noting here:

- The `ExecStart` command is the one you would run by hand anyway:
  `kubectl port-forward -n kubernetes-mcp-server svc/kubernetes-mcp-server 8080:8080`. It forwards
  local port `8080` on the machine to port `8080` of the `kubernetes-mcp-server` service in the
  `kubernetes-mcp-server` namespace. The service is addressed by its short name `svc/...` (rather
  than a pod), so kubectl always resolves it to a healthy backend and the forward keeps working even
  if the pod behind it is rescheduled.
- `Restart=always` with `RestartSec=3` makes systemd restart the port-forward 3 seconds after it
  exits for any reason — this covers kubectl crashing, the cluster connection dropping, or the
  forward dying on a network hiccup.
- `WantedBy=default.target` under `[Install]` means the unit is enabled for your *user* session,
  i.e. it starts whenever your user manager starts.
- Everything runs in user mode, so no root is needed anywhere — neither to create the unit nor to
  run it.
- One unit per forwarded service. If you want to port-forward multiple Kubernetes services, create
  a separate user-mode systemd unit for each one.
- Only `ClusterIP` services that are not already reachable through the cluster's endpoint need this 
  treatment. See the Bonus section at the end to know how to create tunnel using cluster's endpoint.

Now enable it and make sure it also starts at boot, even when nobody is logged in:

```shell
systemctl --user daemon-reload
systemctl --user enable --now kubectl-pf-mcp.service
loginctl enable-linger $USER
```

The `loginctl enable-linger` step is the important one — it keeps your user manager running after
you log out, so the port-forward service stays up (and comes back after a reboot) without anyone
being logged in.

Check that it is running:

```shell
systemctl --user status kubectl-pf-mcp.service
```

At this point, `127.0.0.1:8080` on that remote machine is forwarding to the MCP service in the
cluster. We now tunnel that port to your laptop.

## Step 2 - Configure the SSH tunnel locally

On your laptop, create (or extend) `~/.ssh/config`:

```
Host remote-k8s-tunnels
  LocalForward 127.0.0.1:9101 127.0.0.1:8080
  ExitOnForwardFailure yes
  SessionType none

Host remote-k8s remote-k8s-tunnels
  Hostname remote-ssh-host-with-access-to-k8s-cluster
  IdentityFile the-identity-file-for-authentication
  User remote-server-admin-user
  Compression yes
```

A few things worth noting here:

- **There are two host blocks, and their order matters.** SSH applies the *first* value it finds for
  each keyword, reading the file top to bottom. The tunnel-only block comes first so that the
  `LocalForward` directive is picked up, and the second, general block below it defines the
  actual connection parameters (`Hostname`, `IdentityFile`, `User`) for **both** hostnames.
- The second block lists both `remote-k8s` and `remote-k8s-tunnels`. That means you get two ways
  to use the same server: `ssh remote-k8s` gives you a normal interactive shell, while
  `remote-k8s-tunnels` is reserved for the tunnel session.
- `ExitOnForwardFailure yes` makes SSH exit immediately if the local forward cannot be bound —
  otherwise autossh would think everything is fine while the tunnel silently does nothing.
- `SessionType none` tells SSH not to open an interactive shell for the tunnel connection.
  
> Note: `remote-k8s` and `remote-k8s-tunnels` are just two host aliases that I chose. You can
> choose your own names. Adapt the commands below once you change these names.

## Step 3 - Install autossh

```shell
sudo apt install autossh
```

## Step 4 - Start the tunnel in the background

```shell
autossh -f remote-k8s-tunnels
```

`autossh` opens the SSH connection with the local forward and keeps watching it, reconnecting
automatically whenever the connection drops — after network outages, laptop sleep/wake cycles, etc.
The `-f` flag sends it to the background.

## Step 5 - Normal SSH sessions still work

Because the same config file defines the general `remote-k8s` host, you can still get a plain
interactive session on the remote server:

```shell
ssh remote-k8s
```

## Verify

On your laptop, the service should now be reachable:

```shell
curl http://127.0.0.1:9101
```

And it should survive anything: reboot the remote server, kill the SSH connection, suspend the
laptop — the systemd unit and autossh will bring everything back on their own.

## Bonus - Tunneling additional ports with the same setup

The same tunnel can carry any number of extra local forwards — for example, if you want to reach
the remote Kubernetes cluster's API endpoint directly from your laptop. Suppose the cluster's
endpoint is `cluster-endpoint.example.com` (an IP address works just as well), listening on ports
`80` and `443`. You can add them to the tunnel-only host block:

```
Host remote-k8s-tunnels
  LocalForward 127.0.0.1:9080 cluster-endpoint.example.com:80
  LocalForward 127.0.0.1:9443 cluster-endpoint.example.com:443
  LocalForward 127.0.0.1:9101 127.0.0.1:8080
  ExitOnForwardFailure yes
  SessionType none
```

Each `LocalForward` line adds one more tunnel on top of the single SSH connection.

**After editing `~/.ssh/config`, you must restart autossh** for the changes to take effect —
autossh only reads the config when it starts:

1. Kill the running autossh process:
   ```shell
   pkill -f "autossh .*remote-k8s-tunnels"
   ```
2. Start it again:
   ```shell
   autossh -f remote-k8s-tunnels
   ```

## Tested environment

This setup was tested on:

- **Local machine:** Ubuntu 24.04 Desktop
- **Middle machine (bastion host with access to the remote cluster):** Ubuntu 24.04 Server

Adopt the details (package manager, paths, service names, etc.) according to your own environment.

## Summary

- `kubectl port-forward` runs as a `systemctl --user` service with `Restart=always` and
  `loginctl enable-linger`, so the forward to the cluster service is always there and comes back
  after reboots.
- The SSH config defines a tunnel-only host (`remote-k8s-tunnels`) with the `LocalForward` rules,
  placed above the general host block that defines the actual connection settings.
- `autossh` maintains the SSH tunnel with automatic reconnection.
- The result is an always-on path from your laptop to a `ClusterIP` service in a remote Kubernetes
  cluster — no Ingress, no Gateway API, no public exposure.
