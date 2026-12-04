# How the updater works

Administrators only. The download address is fixed in the code (GitHub's own hosts, https only).

1. **Check** (nightly, and the **Check now** button): reads the latest GitHub release, shows its version and notes.
2. **Update now**: downloads the release zip (one folder per module, core `fs_crew` first; every module must carry the same version) and its checksum into a staging folder next to the add-on, then checks it *before changing anything*: checksum matches, one top-level `fs_crew` folder, no unsafe paths, a valid manifest, a newer version, every Python file compiles (in every module), every XML file is well formed, every file the manifest lists is there, and the Odoo apps it needs are installed. Any failure stops with a plain message and nothing changes.
3. Odoo tries its own database backup into the data folder (`fs_crew_backups`), and says so if it could not.
4. **Swap**: the live folder moves to `.fs_crew_updates/previous/fs_crew` (a hidden folder beside it, so Odoo never lists it as an add-on) and the new folder takes its place. If the second step fails the first is undone.
5. Page says **Restart Odoo to finish** with the exact restart line (Docker detected: `docker restart <container>`).
6. After the restart the page and a top-bar button say **Update waiting**. **Finish update** refreshes the Apps list and runs Odoo's own module upgrade for every installed FS Crew module, core first. A new part that came with the update (not installed here) is listed as "Available but not installed"; install it under Apps.
7. **Go back to the previous version** swaps the folders back (restart again). Database changes from a newer version stay; the older code ignores them.

Not covered: a release that breaks only once Odoo loads it can stop Odoo starting. Fix by hand: rename `.fs_crew_updates/previous/fs_crew` over `fs_crew` and restart. Try releases on a test copy first if you can.

Apps store build: set the system parameter `fs_crew.self_update` to `0` to hide the Update button.
