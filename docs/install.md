# Installing FS Crew (one time)

1. Put the `fs_crew` folder in the folder Odoo loads custom add-ons from (the official Docker image uses `/mnt/extra-addons`). **Mount the whole add-ons folder into the container, not just the `fs_crew` folder**, so Odoo can swap it during an update.
2. Let Odoo write there (this is what lets the Update button work). Docker example, run on the server:
   `sudo chown -R 101:101 ./addons`  (101 is the `odoo` user inside the official image; use your add-ons folder)
3. Restart Odoo, then Apps > Update Apps List > install **FS Crew**.
4. Settings > FS Crew shows the version, a **Check now** button and a **Roles** and **Business settings** section.

If step 2 is missing, the settings page says so and shows the exact line to run. Nothing breaks: you can still update by hand (replace the folder, restart Odoo, click Finish update).

Also useful: set Docker to restart the container on a crash (`restart: unless-stopped`). While the repository is private, paste a read-only GitHub access key into Settings > FS Crew.
