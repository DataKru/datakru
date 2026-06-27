# Git & GitHub (canonical repo)

## Use this repo only

| | |
|--|--|
| **Remote** | `https://github.com/DataKru/datakru.git` |
| **Local name** | `origin` |
| **GitHub login** | [iamaditya00010](https://github.com/iamaditya00010) (org member with push access) |

```bash
git remote -v
# origin  https://github.com/DataKru/datakru.git (fetch)
# origin  https://github.com/DataKru/datakru.git (push)

git push -u origin <branch>
```

CLI auth:

```bash
gh auth login -h github.com   # sign in as iamaditya00010
gh auth status
```

CI and release notifications should come from **DataKru/datakru** on `main` / PRs to `main`.

## Ignore (deprecated mirror)

Do **not** push, open PRs, or watch CI on:

**`iamadityapadhi/datakru`**

That copy is an old personal-namespace mirror. It is not the product repo. You can archive it on GitHub or disable Actions there to stop duplicate failure emails.

If you still have a remote named `iamadityapadhi`:

```bash
git remote remove iamadityapadhi
```

## Docker Hub vs GitHub

Docker images use the **`iamaditya010`** Docker Hub namespace (`iamaditya010/datakru-app`). That is unrelated to the GitHub user `iamadityapadhi`.
