---
layout: post
title:  "How to mount a remote folder over SSH"
description: "Mount a remote folder over SSH with sshfs so files on a remote server appear as a local directory. Three short steps, no extra tooling."
categories: [linux]
tags: [ssh, linux]
---

Mounting a remote folder over SSH makes files on a remote server available as a local folder — no copying back and forth. This post shows the three steps involved: install `sshfs`, create a local mount point, and mount the remote directory.

1. Install sshfs: `sudo apt install sshfs`
2. Create a local folder: `mkdir remote-data`
3. Do the mount: `sshfs -o IdentityFile=<path-to-user-identitiy-file> <remote-user-name>@<remote-server-dns-ip>:<path-on-remote-server> ./remote-data`
