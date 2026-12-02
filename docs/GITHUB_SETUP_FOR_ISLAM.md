# Free Windows build: what Islam does (about 5 minutes)

1. Open github.com, sign up (free). Confirm the email.
2. Top right "+" > New repository. Name: mixeldabbah-build. Choose Private. Do NOT tick README, .gitignore or license. Click Create repository.
3. Top right your picture > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.
   - Token name: mixeldabbah. Expiration: 30 days.
   - Resource owner: your account.
   - Repository access: Only select repositories > mixeldabbah-build.
   - Repository permissions (set only these three, leave everything else No access):
     - Contents: Read and write   (push the code)
     - Workflows: Read and write  (push the file .github/workflows/windows.yml)
     - Actions: Read and write    (start the build and download the .vst3 result; Read-only is enough to download, write is needed to start a run by hand)
     (Metadata: Read is added automatically.)
   - Generate token. Copy it once. Paste it ONLY into the secure link we send you. Never in chat.
Docs-verified (docs.github.com, permissions-required-for-fine-grained-PATs): artifact download and run listing need Actions read; dispatching a run needs Actions write. Workflows permission for pushing files under .github/workflows is the documented requirement (third-party note in kdeldycke/repomatic token.py agrees; Contents/Actions alone cannot do it).
