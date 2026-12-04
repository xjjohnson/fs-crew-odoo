# Auto-merge

A pull request merges by itself once the **Tests** check (job `odoo`) is green, unless it raises the version in `fs_crew/__manifest__.py`. A version bump publishes a release the updater can install, so it waits for a manual merge.

Switch on these two settings once (GitHub Settings for the repository). The workflow cannot do this itself:

1. **Settings > General > Pull Requests > Allow auto-merge.**
2. **Settings > Branches (or Rules) > protect `main`: Require status checks to pass, and add the check named `odoo`.** Without this, GitHub merges at once instead of waiting for the tests.

No secret is needed; the workflow uses GitHub's built-in token. Merges made by that token do not start other workflows, which is fine because a merge without a version bump publishes nothing.
