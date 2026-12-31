---
layout: post
title:  "How to install a read-only MCP server in Kubernetes cluster and connect OpenCode with it"
description: "Install the read-only Kubernetes MCP server in a cluster and connect OpenCode to it, with scoped RBAC and no public exposure."
categories: [ai, kubernetes]
tags: [kubernetes, mcp, ai]
---


**MCP** (Model Context Protocol) lets an AI coding agent such as **OpenCode** talk to external
systems through a standardized protocol. [kubernetes-mcp-server](https://github.com/containers/kubernetes-mcp-server)
exposes your Kubernetes cluster over MCP: once OpenCode is connected, you can ask it things like
*"why is that pod in CrashLoopBackOff?"* or *"list pods with high restart counts"* and it queries
the cluster itself instead of guessing.

This guide installs the server **read-only**, inside the cluster, with a carefully scoped RBAC
policy, and exposes it only via `kubectl port-forward` — no Ingress, no Gateway API, nothing
public. By the end, OpenCode can help you diagnose your cluster, and it is structurally incapable
of changing anything in it.

The flow looks like this:

```mermaid
flowchart TD
    oc["OpenCode<br/>(your laptop)"] --> pf["kubectl port-forward"]
    subgraph cluster[Kubernetes cluster]
        mcp["kubernetes-mcp-server<br/>(read-only, ClusterIP:8080)"]
    end
    pf --> mcp
    
```

> Prerequisites: a cluster you can reach with `kubectl`, Helm installed on your machine, and OpenCode installed.
> The [chart's own README](https://github.com/containers/kubernetes-mcp-server/blob/main/charts/kubernetes-mcp-server/README.md)
> was the starting point for this setup; this article walks through the full path end-to-end.

## Step 1 - Create a values file

Create a `values.yaml`. The key choices in it:

- Ingress and HTTPRoute are **disabled on purpose** — we want port-forward access only.
- RBAC is customized: the server gets an `extended-cluster-reader` role plus the built-in
  `view` role, both limited to `get`, `list` and `watch` verbs — no writes, anywhere.
- `config.read_only: true` puts the MCP server itself in read-only mode as a second safety layer.

```yaml
ingress:
  enabled: false

httpRoute:
  enabled: false

rbac:
  create: true
  extraClusterRoles:
    - name: extended-cluster-reader
      rules:
        - apiGroups: [""]
          resources:
            - nodes
            - nodes/proxy
            - nodes/stats
            - persistentvolumes
            - componentstatuses
            #- secrets
          verbs: ["get", "list", "watch"]
        - apiGroups:
            - apps
            - autoscaling
            - batch
            - policy
            - admissionregistration.k8s.io
            - apiextensions.k8s.io
            - apiregistration.k8s.io
            - authentication.k8s.io
            - authorization.k8s.io
            - ceph.rook.io
            - certificates.k8s.io
            - coordination.k8s.io
            - crd.projectcalico.org
            - csi.ceph.io
            - discovery.k8s.io
            - events.k8s.io
            - flowcontrol.apiserver.k8s.io
            - gate.v3.haproxy.org
            - gateway.networking.k8s.io
            - gateway.networking.x-k8s.io
            - metrics.k8s.io
            - monitoring.coreos.com
            - networking.k8s.io
            - node.k8s.io
            - objectbucket.io
            - operator.tigera.io
            - policy.networking.k8s.io
            - projectcalico.org
            - rbac.authorization.k8s.io
            - resource.k8s.io
            - scheduling.k8s.io
            - storage.k8s.io
          resources: ["*"]
          verbs: ["get", "list", "watch"]
  extraClusterRoleBindings:
    - name: use-view-role
      roleRef:
        name: view
        external: true
    - name: use-extended-cluster-reader
      roleRef:
        name: extended-cluster-reader

config:
  read_only: true
```

A few things worth noting here:

- **The apiGroups list must match your cluster.** The `extraClusterRoles` entry grants read access
  to `apps`, `metrics.k8s.io`, `networking.k8s.io` and a long tail of CNI/CSI/operator groups —
  but *every cluster has its own installed APIs*, and missing apiGroups mean the MCP server simply
  won't get to list those resources. Dump the actual api groups on **your** cluster and adjust:

  ```shell
  kubectl api-resources --no-headers | awk '{print $(NF-2)}' | grep '/' | cut -d/ -f1 | sort -u
  ```

  Anything from that list that's relevant to your cluster (and absent from the values file) should
  be added under `apiGroups`. The `verbs` stay `["get", "list", "watch"]` — that's what keeps this
  read-only.

- **Secrets stay commented out.** The core-API rule has `#- secrets` — intentionally. With secrets
  readable, the MCP server (and therefore any client that reaches it) could read *every secret in
  the cluster*. If your diagnosis genuinely needs secret inspection (you almost certainly don't),
  uncomment it deliberately and understand the blast radius.

- `roleRef.external: true` on the `view` binding tells the chart that `view` is an existing
  built-in ClusterRole, so it references it as-is instead of prefixing the release name. The
  `extended-cluster-reader` binding has no `external` flag, so the chart creates and binds the
  custom role defined above.

- `config.read_only: true` is enforced by the MCP server itself: mutating tools are not offered at
  all. Even if the RBAC above were loosened later, this flag keeps the server from writing.

## Step 2 - Install the Helm chart

```shell
helm upgrade --install \
  cluster-mcp-readonly oci://ghcr.io/containers/charts/kubernetes-mcp-server \
  --namespace cluster-mcp-readonly --create-namespace \
  --set fullnameOverride=kubernetes-mcp-server \
  --values values.yaml
```

The chart lands in a dedicated `cluster-mcp-readonly` namespace with its own ServiceAccount, whose
token the server pod uses to authenticate to the API server — with exactly the permissions we
defined above, and nothing more.

`--set fullnameOverride=kubernetes-mcp-server` pins the names of the chart-created resources
(Service, Deployment, ServiceAccount) to a fixed `kubernetes-mcp-server` instead of the
default release-prefixed names. That keeps the address used in the next step —
`svc/kubernetes-mcp-server` — stable regardless of what you named the release.

The chart's default install creates an Ingress; we turned that (and the Gateway API route) off
deliberately so the server is **never exposed outside the cluster network**. The next step punches
a deliberate, local-only hole instead.

## Step 3 - Port-forward to the service

From a terminal with cluster access:

```shell
kubectl port-forward -n cluster-mcp-readonly svc/kubernetes-mcp-server 8080:8080
```

This forwards `127.0.0.1:8080` on your machine to the MCP server's `ClusterIP` service. The
service is addressed by its short name (`svc/...`) rather than a specific pod, so the forward
always resolves to a healthy backend even if the pod is rescheduled.

> **Keep this terminal open.** The port-forward is what makes the server reachable from your laptop;
> closing the terminal takes the connection down with it. If you'd rather not think about it, see
> the always-on section below.

## Step 4 - Add the MCP server to OpenCode

Run this **from within your project folder**, because `opencode mcp add` creates/updates the
`opencode.json` configuration there:

```shell
opencode mcp add cluster-mcp --url http://127.0.0.1:8080/mcp
```

That's it. Open OpenCode inside the same project folder and ask it about your cluster — for
example:

- *"Which pods are not running and why?"*
- *"Show me recent events in namespace foo"*
- *"Why is the ingress for my service returning 503?"*

## Make it always-on (optional)

The manual `kubectl port-forward` from Step 3 works fine for ad-hoc sessions, but it dies with
your terminal. If you want the MCP server always available, run the port-forward as a user-mode
systemd service:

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

```shell
systemctl --user daemon-reload
systemctl --user enable --now kubectl-pf-mcp.service
loginctl enable-linger $USER
```

`Restart=always` plus `loginctl enable-linger` means the forward comes back after network hiccups
and after reboots, with nobody logged in. Point OpenCode at it as before.

## Bonus - Reaching a remote cluster through a bastion host

If your machine does **not** have direct access to the cluster and reaches it only through a
jump/bastion host, run the systemd port-forward service on the bastion and tunnel the bastion's
port to your laptop with `autossh` + an SSH `LocalForward`.
The full double-tunnel setup — user-mode systemd unit, SSH config with a tunnel-only host block, 
and an auto-reconnecting autossh — is covered in a companion article:

**[How to keep an always-on, auto-reconnecting tunnel to a remote Kubernetes cluster]({{ site.baseurl }}/2026/12/30/how-to-keep-an-always-on-tunnel-to-a-remote-kubernetes-cluster.html)**

## Summary

- The [kubernetes-mcp-server](https://github.com/containers/kubernetes-mcp-server) Helm chart
  gives OpenCode (or any MCP client) first-hand access to your cluster for diagnostics.
- RBAC is scoped to `get`/`list`/`watch` on the api groups you actually need — check them against
  your cluster with `kubectl api-resources` — and `config.read_only: true` adds a second,
  server-enforced safety layer.
- Secrets stay commented out of the RBAC rules unless you consciously decide otherwise.
- No Ingress, no Gateway API: access is a local `kubectl port-forward`, optionally kept alive by a
  user-mode systemd service — or, through a bastion host, by an autossh double tunnel.
