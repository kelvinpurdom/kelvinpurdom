# Commit heatmap for your GitHub profile README

## 1. Copy the files into your `kelvinpurdom/kelvinpurdom` repo

```
scripts/commit_heatmap.py
.github/workflows/commit-heatmap.yml
```

## 2. Add this to `README.md`

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/commit-heatmap-dark.svg">
  <img alt="Commits per day" src="assets/commit-heatmap-light.svg">
</picture>
```

GitHub swaps in the dark version automatically for visitors using dark mode.

## 3. Run it

Push, then go to **Actions → Commit heatmap → Run workflow**. After that it
updates itself every day at 02:00 UTC.

## Optional: include private repos

The built-in `GITHUB_TOKEN` only sees commits to public repos. To count private
ones as well:

1. Create a fine-grained or classic personal access token with `read:user` scope
   (classic: also `repo` for private repos).
2. Add it as a repository secret named `HEATMAP_TOKEN`
   (Settings → Secrets and variables → Actions).

The workflow picks it up automatically.

## Try it locally

```bash
python3 scripts/commit_heatmap.py --demo
GITHUB_TOKEN=ghp_xxx python3 scripts/commit_heatmap.py --user kelvinpurdom
```

To change colours, edit the `scale` lists in `THEMES` at the top of the script.
