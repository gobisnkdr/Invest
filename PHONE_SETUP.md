# Put Invest Desk on your phone (one-time setup)

1. Create a free account at github.com, then a new **public** repository named `invest-desk`.
2. On a computer, unzip the app. In the repository choose "Add file > Upload files" and drag in
   everything INSIDE the invest-agent folder. Commit to `main`.
3. Check that `.github/workflows/publish.yml` is listed. Hidden folders are often skipped: if so,
   choose "Add file > Create new file", type that exact path as the name, paste the file's text, commit.
4. Settings > Pages > Source: **GitHub Actions**.
5. Actions tab > "Refresh Invest Desk" > Run workflow. Wait for the green tick.
6. On the phone open `https://YOUR-USERNAME.github.io/invest-desk/`.
   Android Chrome: menu > Add to Home screen > Install. iPhone Safari: Share > Add to Home Screen.

## Good to know
- The site and repository are public: anyone with the address can see the picks. Amounts, goals and
  rates you type stay in your phone's browser. Keep it for yourself and do not share it as advice.
- Refresh is scheduled about every 30 minutes on weekdays. GitHub can delay or skip runs.
  Check the "Updated" time at the top of the app.
- Alerts appear only while the app is open.
- To change stocks or macro scores, edit config.json on GitHub.
- If a run fails, the last good data stays online; open the run in Actions to see why.
- GitHub may pause schedules on inactive repositories; re-enable them in the Actions tab.
