# Security policy

The 0.3.0 preview is experimental. Development follows main and there is no supported production branch. Use a private test account with disposable data. Never submit real credentials to test the vault.

## Private reporting

Use **Security → Report a vulnerability** [on GitHub](https://github.com/ichitrang/nexOS/security/advisories/new) if available. If unavailable, use a private channel listed on [the maintainer profile](https://github.com/ichitrang). If neither exists, request a private contact in an issue without describing the finding. Keep sensitive details out of public issues and pull requests.

Include the affected commit, component, environment, impact and minimal reproduction with synthetic data. Remove session URLs, tokens, private keys, workspace contents and identifying paths. Coordinate disclosure privately while the report is assessed.

## Testing boundaries

Keep the API local. Avoid shared terminals and screen recordings during startup. Stop the server after testing. Run privileged build scripts only after review in a disposable VM with no host disks attached. Never publish a root filesystem containing a login password. Report suspected upstream defects to the relevant upstream security team as well.
