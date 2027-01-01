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

## Presenting from two computers

This optional mode shares the selected example in the private project. Each person needs a copy of the latest main branch, Python 3.12 and an existing GitHub CLI installation. The browser-only guided demo does not require Qwen.

1. Run `gh auth status --hostname github.com` in your terminal. Check the active account is your own. If the sign-in has expired, use the [GitHub CLI browser sign-in](https://cli.github.com/manual/gh_auth_login) with `gh auth login --hostname github.com --web` on your own computer. Never paste a password, token or code into AgentGuard.
2. Confirm `gh repo view G3rges2025/AgentGuard --json visibility,viewerPermission` shows PRIVATE and access to write. The GitHub website, Git and GitHub CLI can each have separate sign-ins.
3. On each computer open **Run-Team-Demo.cmd** on Windows, or run `python -B -S serve.py --team --open` from the project. Keep the terminal running. Each person uses their own local browser URL. No server is exposed to the other computer.
4. Both choose **Sync demo → Join private demo**. When the status says **Team linked**, select **Data export** on one computer. Wait for the next check, normally about 15 seconds plus request time. Confirm the other shows **Held for review**. Then select **App crash** on the other computer and confirm the first shows **Technical support**.
5. Select **Team linked → Disconnect** on both computers, then press Ctrl+C in each terminal. Closing or reloading the page also ends polling. An update already submitted can still finish.

The repository’s separate `demo-sync` branch stores a format version and a number from 0 to 3 in `.agentguard/demo.json`. Changing the number creates a GitHub commit with normal account metadata and history. All repository collaborators can see that history. No input text, credentials, scores, model files or local code are included in this update. No need to merge that branch into main.

Each read verifies the private repo identity. Updates check the previous file revision and stop on conflicts. If a connection fails, the app returns to local use. Check your sign-in and choose **Retry sync → Join private demo**. GitHub checks can take several seconds. If two people click at once, rejoin to read the latest step before trying again.

## Before sharing a change

Run the [offline checks](README.md#verify-locally). Try the four examples in **Run batch**. Open the export request and check that the final result is **REVIEW**. Keep the permission check in charge of every proposal. An uncertain result or an error must never become permission.

Keep model files, credentials, personal details, session exports, and local environments out of Git. Use only synthetic tickets. Preserve the original results and frozen study files. Give new experiments their own inputs and output directories. Clearly identify who wrote and reviewed the labels, and record the method before testing.

For a reviewer demo, build a separate HTML file with `python -B -S standalone.py --demo`. Test it offline before sharing. It contains the lightweight browser model and the archived synthetic experiments. It cannot contact GitHub or a running Qwen instance. Keep all distribution private until explicitly approved.
