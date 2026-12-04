# Installing FS Crew (one time)

These steps are for Odoo running as a **systemd service** (for example in a Proxmox LXC container, or any Linux server). Docker notes are at the end.

1. **Put the `fs_crew` folder in the folder Odoo loads custom add-ons from** (the `addons_path` line in `odoo.conf`; a normal folder on the server).
2. **Let the Odoo user write there.** This is what lets the Update button swap folders. Run this on the server, using your add-ons folder and the user your Odoo service runs as (often `odoo`):
   `sudo chown -R odoo:odoo /path/to/your/addons`
   The settings page also shows this exact line, filled in, when it finds Odoo cannot write there.
3. Restart Odoo (`sudo systemctl restart odoo`), then in Odoo: Apps > Update Apps List > install **FS Crew**. If you use OCA Field Service, also install **FS Crew - Field Service** (app ids for jobs and equipment).
   **Putting a release in by hand** (only for the first time, or when the Update button cannot do it): unzip the release into your add-ons folder (it holds `fs_crew`, `fs_crew_fieldservice` and `fs_crew_food`), then give Odoo ownership of **every** FS Crew folder, including any new one, with the same `chown -R` line as step 2. A folder left owned by root makes the Update button stop with a message that shows the exact line to run.
4. Settings > FS Crew shows the version, a **Check now** button, **Roles** and **Business settings**.

**Restart button.** After an update, the page offers a **Restart Odoo** button. It uses Odoo's own in-place restart, so it needs no `sudo` and no extra service setting. Odoo is away for about a minute and the page opens again by itself. If you would rather do it yourself the page also shows the exact `systemctl` line.

The repository is public, so no GitHub access key is needed. (If it is ever made private again, paste a read-only key into Settings > FS Crew.)

## If Odoo runs in Docker instead
Mount the **whole** custom add-ons folder into the container (not only `fs_crew`), run `docker exec -u 0 <container> chown -R <odoo uid>:<odoo gid> /mnt/extra-addons`, and keep `restart: unless-stopped` on the container so a crash comes back. The Restart button works the same way. The settings page fills in `docker restart <container>` for the by-hand line.

## If a page shows an error right after an update

The Restart button restarts Odoo and then finishes the upgrade by itself. If you restarted some other way (for example `systemctl restart odoo`) and Settings shows a plain "Internal Server Error", the new files are running on the old database. Finish the upgrade from the server (use your own database name, from `db_name` in `odoo.conf`):

```
sudo systemctl stop odoo
sudo -u odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d YOURDB -u fs_crew,fs_crew_fieldservice --stop-after-init
sudo systemctl start odoo
```

(Leave `fs_crew_fieldservice` or `fs_crew_food` out of `-u` if it is not installed; use `-i` to install one. `fs_crew_food` goes on the food business Odoo only.)
