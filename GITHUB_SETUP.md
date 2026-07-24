# Push to GitHub

Recommended repository name:

```text
failure-forensics-ai-pipelines
```

Create an empty repository on GitHub, then run:

```powershell
git init
git branch -M main
git add .
git commit -m "feat: launch AI Pipeline Failure Forensics"
git remote add origin https://github.com/YOUR_USERNAME/failure-forensics-ai-pipelines.git
git push -u origin main
```

For later changes:

```powershell
git add .
git commit -m "describe your change"
git push
```

The included GitHub Actions workflow runs tests and builds the Docker image on pushes and pull requests.
