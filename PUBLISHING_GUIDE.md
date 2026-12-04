# OSCF Capture Guardian — publishing checklist

Recommended repository name: `oscf_capture_guardian` (the name `oscf_apture_Guardian` appears to omit the `c` in `capture`).

The repository is **not created automatically by this package**. GitHub URLs are not live until the user creates the repository and pushes the files.

## Before going public

1. Review `README.md`, confirm source authorship, check dependency licenses and project license, and run tests.
2. Keep `demo/` synthetic samples. DO NOT upload `runs/`, user LMDB/MP4, human review records, private RoboInter-derived GIFs, or secrets.
3. If MIT is your chosen license, review the included `LICENSE` and change copyright-holder text if appropriate.
4. Create a new *public* GitHub repository called `oscf_capture_guardian` with **no auto-generated README or license** (the package already includes those), then push the project files.
5. Replace `[REPO_URL]` in `COMMUNITY_POSTS_EN.md` with the actual repo URL; verify all commands on a clean clone.
6. Ask collaborators for an authorized sample or sanitized trace; do not encourage public sharing of private capture footage.

## Example command-line publishing workflow

If the GitHub CLI is installed and authenticated, run these commands **inside the project folder** (do not repeat the command in the old `oscf_cv_mvp` repository):

```powershell
git init
git add .
git commit -m "Initial OSCF Capture Guardian research preview"
gh repo create oscf_capture_guardian --public --source . --remote origin --push
```

If the repo already exists, skip `gh repo create`, add its actual remote URL, then `git push -u origin main` from the intended branch. No remote actions were performed by this release builder.

## Outreach emphasis

- The problem is **late detection of unusable or questionable annotations**, not a verified industry-wide “low effective data rate.”
- Current implementation performs **end-of-episode replay QA**, not capture-time AI inference.
- Test status: synthetic end-to-end regression passes; a user has run it on 19 RoboInter Demo videos, with spot-checked candidates. No fully labeled error benchmark, no demonstrated zero false positives or validation of recapture decisions.
- Future adapter targets (not supported yet): LeRobot, Isaac Lab HDF5, MuJoCo and ROS/Gazebo recordings.
