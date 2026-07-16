# OpenSSH SFTP

## 1. Purpose

Provide secure file transfer access without exposing the remainder of the server filesystem.

The SFTP service shares the same canonical storage used by Samba while satisfying OpenSSH chroot security requirements.

---

## 2. Installation

Host-installed service.

Package:

openssh-server

---

## 3. Configuration

Configuration file:

/etc/ssh/sshd_config

Match Group:

sftpusers

Transfer user:

transfer

Chroot:

/var/sftp/%u

Subsystem:

internal-sftp

Shell:

/usr/sbin/nologin

---

## 4. Data Location

Canonical storage

/srv/shared

Visible inside SFTP

/upload

Implementation

/srv/shared
        │
        └── bind mount
                │
                ▼
/var/sftp/transfer/upload

---

## 5. Network Exposure

LAN
Tailnet

No public exposure.

Future public access is not planned.

---

## 6. Authentication

Username/password

Transfer account:

transfer

Group:

sftpusers

No interactive shell access.

---

## 7. Backup

No dedicated backup required.

Files reside inside:

/srv/shared

and are therefore included in the normal host backup strategy.

---

## 8. Operations

Verify SSH configuration

sudo sshd -t

Reload SSH

sudo systemctl reload ssh

Verify bind mount

findmnt /var/sftp/transfer/upload

Test SFTP

sftp transfer@localhost

---

## 9. Notes

OpenSSH requires every directory in the chroot path to be owned by root and not writable by non-root users.

To preserve the existing Samba implementation, the SFTP upload directory is implemented as a bind mount from /srv/shared into /var/sftp/transfer/upload.

ACLs grant the transfer account write access without changing ownership of the canonical storage.
