# Samba Host Configuration

## Installed Package

samba

## Configuration File

`/etc/samba/smb.conf`

## Managed Share

`/srv/shared`

## Service

`sudo systemctl status smbd`

## Restart

```bash
sudo systemctl restart smbd
```

## Validate Configuration

```bash
sudo testparm
```

## Notes

Samba is installed directly on the Ubuntu host to provide native SMB file sharing.

The service authenticates local users and exports `/srv/shared`.
