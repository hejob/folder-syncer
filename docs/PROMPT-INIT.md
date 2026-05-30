A local folder backup tool to cloud
---

# objective

To create a local tool for cofiguring folders to be synced to cloud for backup

# functionalities

- both desktop and commandline
- across OS, firstly both macos and windows
- can configure on multiple folders, to set different backup sync method on every one of them
- backup target, firstly is a gcloud folder (root folder)
- basic settings is to set one folder to be syncable to one gcloud subfolder
- LATER: other settings: backup version controls mode: not only sync to subfolder but create multiple backup version folders, can control its parameters like version quantities, backup time, update confirmation/strategies
- LATER: cron service for backup operations
- LATER: see the cloud side folder statuses

# requirements

- compact in size
- not too slow or memory/cpu consuming
- multiple OSes

# tasks

First plan the methods to develop this project.
Then create first version.
Should write an appropriate GEMINI.md, and can set recommendation skills if needed.
Take into considerations of agenet token reduction issues, ways to reduce costs.
Note that the app may becomes complex, should structure and set the guardrails from day one.
