# Publish the prepared project

The local repository and release bundle are prepared independently of GitHub authentication. The current `assets.json` publication field records whether an upload has actually occurred; a local build is not a published release.

## Repository

Choose the owning GitHub account/organization, visibility, and a license for original project code. The proposed repository name is `bdp-s580-clean-home`. Keep `dist/` and original firmware out of Git history. Review [third-party attribution](../THIRD_PARTY.md) separately from the code-license choice.

With an authenticated GitHub CLI and the desired visibility substituted:

```sh
gh repo create OWNER/bdp-s580-clean-home --private --source . --remote origin --push --description "Sony BDP-S580 firmware research: simpler Home, disc playback, PRML/xDb tools, and fixed-layout rebuilds"
```

Use `--public` only when that is the chosen publication scope. If the remote already exists, inspect it and add the intended remote explicitly rather than rerunning creation or force-pushing.

## Experimental release

The release should be marked **prerelease**, because 0635 has not yet been tested on the player. Upload the files enumerated by [assets.json](../releases/0635/assets.json), plus `SHA256SUMS`, from `dist/0635`. Use the release notes from `releases/0635/README.md`. The supplied ISO has already been verified; do not regenerate it during upload.

```sh
gh release create m07-r0635 --prerelease --title "M07.R.0635 — clean Home experiment" --notes-file releases/0635/README.md
gh release upload m07-r0635 dist/0635/*
```

Shell wildcard handling varies; enumerate asset paths explicitly if the shell passes the wildcard literally. After upload, inspect the remote asset list, download the assets into a fresh verification directory, and compare every checksum. Record the repository/release URLs and publication status in `assets.json` only after successful verification.

GitHub recommends Releases for distributing large binary files separately from Git history. See [GitHub's large-file guidance](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).

## Before announcing

Run the checks in the build guide, confirm the latest hardware status is accurate, and verify that no source file contains personal paths or credentials. Include the tested model/input scope, the package/runtime-version distinction, and recovery limits in the release announcement.
