# Auto-merge

A pull request merges by itself once the **odoo** check (the tests) is green, unless it raises the version in `fs_crew/__manifest__.py`. A version bump publishes a release the updater can install on a real server, so it waits for a manual merge.

The `Auto-merge` workflow turns on GitHub's own auto-merge for each eligible pull request. GitHub itself then waits for the required check, so a pull request cannot merge before the tests pass. No secret is needed.

## Two settings, switched on once in GitHub

1. **Allow auto-merge.** Repository **Settings > General**, scroll to **Pull Requests**, tick **Allow auto-merge**.
2. **Require the check on `main`.** Repository **Settings > Rules > Rulesets > New ruleset > New branch ruleset**.
   - Name: `main needs tests`. Enforcement status: **Active**.
   - Target branches: **Add target > Include default branch**.
   - Tick **Require status checks to pass**, press **Add checks**, choose **odoo**. (If it is not in the list yet, type `odoo` and add it; a pull request has to have run it once.)
   - Leave **Require a pull request before merging** on. Do not add required reviews, or a lone maintainer could not merge.
   - Create.

Without step 2 GitHub refuses to turn auto-merge on (nothing to wait for), so nothing merges early. Version-bump pull requests are never given auto-merge.
