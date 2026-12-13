# Devin reference

Use this reference only when running `url-daily-digest` inside Devin.

## gh shim on a Devin VM

On a Devin VM the system `gh` is a wrapper that injects the session's GitHub
credentials. A directly downloaded release binary may report `gh auth login`
even though plain `gh` works. In that case copy the wrapper outside the repo
and point its `gh-bin` at the newer binary:

```sh
mkdir -p ~/.local/gh-artifact-wrapper
cp /opt/.devin/package/custom_binaries/gh ~/.local/gh-artifact-wrapper/gh
cp /path/to/downloaded/gh ~/.local/gh-artifact-wrapper/gh-bin
chmod +x ~/.local/gh-artifact-wrapper/gh ~/.local/gh-artifact-wrapper/gh-bin
```

Pass `~/.local/gh-artifact-wrapper/gh` as `--gh` when using that shim.

## Devin Automation shape

A future Devin Automation can invoke this skill with a prompt containing only
the target issue and optional queue name. The automation environment must
provide the two Cloudflare secrets and permission to use gh against
`podhmo/html-sandbox`. The run should be non-interactive: no browser login, no
manual confirmation, and no repository writes besides the skill implementation
itself.
