# Auto-merge

The **Tests** workflow merges a pull request itself once the tests pass, unless the pull request raises the version in `fs_crew/__manifest__.py`. A version bump publishes a release the updater can install on a real server, so it waits for a manual merge.

This does **not** use GitHub's own "auto-merge" setting or branch protection, which a free private repository does not offer. The workflow's last job (`merge`) runs only after the test job succeeds and merges with GitHub's built-in token (no secret). It merges only the exact commit that was tested.

Settings: none needed, as long as GitHub Actions is turned on for the repository. If a merge ever fails with a permissions message, check Settings > Actions > General > Workflow permissions.

Not covered: a pull request that does not run the tests (for example a draft) is never merged by this. Merges made by the built-in token do not start other workflows, which is fine because a merge without a version bump publishes nothing.

Options if you want GitHub's native auto-merge instead: make the repository public, or move to a paid GitHub plan.
