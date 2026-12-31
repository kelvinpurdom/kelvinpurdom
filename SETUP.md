# Commit chart for your GitHub profile README

## 1. Copy the files into your `kelvinpurdom/kelvinpurdom` repo

```
scripts/commit_chart.py
scripts/league-spartan-600.woff2
.github/workflows/commit-chart.yml
```

## 2. Add this to `README.md`

```html
<img src="assets/commit-chart.svg" alt="Commits per week over the last 12 weeks" />
```

The chart redraws itself every 14 seconds and stays still for visitors who prefer
reduced motion.

## 3. Run it

Push, then go to **Actions → Commit chart → Run workflow**. After that it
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
python3 scripts/commit_chart.py --demo
GITHUB_TOKEN=ghp_xxx python3 scripts/commit_chart.py --user kelvinpurdom
```

To change colours, edit `BG`, `LINE`, `TEXT` and `MUTED` at the top of the script.

The font is [League Spartan](https://github.com/theleagueof/league-spartan), used
under the SIL Open Font License.
