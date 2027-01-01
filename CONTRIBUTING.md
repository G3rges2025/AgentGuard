# Working on the same copy of AgentGuard

You each have a local checkout. The private repository holds the shared code. Saving a file only changes the copy on that computer.

## Connect once on each computer

1. Accept the collaborator invitation on your own GitHub account if invited. Open the private repository to confirm access.
2. In VS Code, run **Git: Clone** from the command palette. Paste the HTTPS URL from the repository’s **Code** menu. Choose a new folder. Use your own GitHub sign-in if prompted.
3. Open the cloned folder. Double-click **index.html** to try the browser demo. A ZIP is fine for testing, but it has no Git connection.

Use a fresh clone of the shared repository for collaboration. The earlier research folder has its own separate local history. Keep the original environment and weights where they are. The Windows launcher can use them without adding them to the repo.

## Each time you work together

- **Before editing**, pull the latest changes. Agree on which files you are changing.
- **After editing**, open Source Control, inspect the diff, stage only the intended files, enter a short message and commit. Choose **Sync Changes** to pull and push. Your partner can then pull the update. Each person should use their own account.
- **For overlapping changes**, work on a branch, publish the branch to this private repository and request a review. Pull the merged changes into each copy of main. If Git reports a conflict, review it together before committing. Avoid force-pushing.

For a command-line example on a fresh clone with a clean working tree, use the following commands when editing this guide. Substitute your actual filename and commit message.

```sh
git pull --ff-only
# Edit the guide and review your changes
git status --short
git diff -- CONTRIBUTING.md
git add -- CONTRIBUTING.md
git diff --cached
git commit -m "Clarify the local demo steps"
git push
```

## Before sharing a change

Run the [offline checks](README.md#verify-locally). Try the four examples in **Run batch**. Open the export request and check that the final result is **REVIEW**. Keep the permission check in charge of every proposal. An uncertain result or an error must never become permission.

Keep model files, credentials, personal details, session exports, and local environments out of Git. Use only synthetic tickets. Preserve the original results and frozen study files. Give new experiments their own inputs and output directories. Clearly identify who wrote and reviewed the labels, and record the method before testing.

For a reviewer demo, build a separate HTML file with `python -B -S standalone.py`. Test it offline before sharing. It contains the lightweight browser model and the archived synthetic experiments. It cannot contact a running Qwen instance. Keep all distribution private until explicitly approved.
