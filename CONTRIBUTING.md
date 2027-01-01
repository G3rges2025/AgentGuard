# Working on the same copy of AgentGuard

You each have a local checkout. The public repository holds the shared code. Saving a file only changes the copy on that computer.

## Connect once on each computer

1. Accept the collaborator invitation on your own GitHub account if invited. Check that your own account has write access before pushing.
2. In VS Code, run **Git: Clone** from the command palette. Paste the HTTPS URL from the repository’s **Code** menu. Choose a new folder. Use your own GitHub sign-in if prompted.
3. Open the cloned folder. Double-click **index.html** to try the browser demo. A ZIP is fine for testing, but it has no Git connection.

Use a fresh clone of the shared repository for collaboration. The earlier research folder has its own separate local history. Keep the original environment and weights where they are. The Windows launcher can use them without adding them to the repo.

## Each time you work together

- **Before editing**, pull the latest changes. Agree on which files you are changing.
- **After editing**, open Source Control, inspect the diff, stage only the intended files, enter a short message and commit. Choose **Sync Changes** to pull and push. Your partner can then pull the update. Each person should use their own account.
- **For overlapping changes**, work on a branch, push the branch to this repository and request a review. Pull the merged changes into each copy of main. If Git reports a conflict, review it together before committing. Avoid force-pushing.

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

## Presenting from two computers

Two people can change the source code through GitHub. The public website is released separately. Committing a change to this repository does not automatically deploy it.

Live sharing of demo selections across two computers is unavailable in this release. The experimental adapter requires a verified private repository and refuses a public one. Its old demo-sync branch contains only a shared example index and format version in addition to its historical source snapshot. Do not merge that branch into main or place ticket content there.

To present together, open the same lab in two tabs of one browser and choose **Guide**, **Sync demo**, then **Link windows** in both. The [public site](https://agentguard-routing-lab.georgewot22.chatgpt.site/) starts with independent sessions.

## Before sharing a change

Run the [offline checks](LOCAL_SETUP.md#verify-locally). Try the four examples in **Run batch**. Open the export request and check that the final result is **REVIEW**. Keep the permission check in charge of every proposal. An uncertain result or an error must never become permission.

Keep model files, credentials, personal details, session exports, and local environments out of Git. Use only synthetic tickets. Preserve the original results and frozen study files. Give new experiments their own inputs and output directories. Clearly identify who wrote and reviewed the labels, and record the method before testing.

For a reviewer demo, build a separate HTML file with `python -B -S standalone.py`. Test it offline before sharing. It contains the lightweight browser model, the guide and the archived synthetic experiments. It does not send tickets to GitHub or a running Qwen instance. Keep session exports and model weights private.
