# Test Account — echo_base_009

## Identity

- Purpose: Givee Steam Cards Collector test account
- Steam account name: `echo_base_009`
- SteamID64: `76561198656404719`
- Givee account name: `echo_base_009`

## Secret material

The account has a MaFile supplied by the user. The MaFile itself and all secret fields are intentionally **not stored in GitHub**.

Never commit:
- passwords;
- shared_secret;
- identity_secret;
- AccessToken / RefreshToken;
- SteamLogin / SteamLoginSecure;
- SessionID / WebCookie / OAuthToken;
- browser cookies or persistent browser profiles.

## Runtime storage

The MaFile must be imported into the project's encrypted Vault using the existing MaFileImporter/VaultCore flow.

Expected lifecycle:

`MaFile → validation → Vault import → account record → runtime authentication`

Vault Object ID and import/session status should be added here only after the local Vault operation succeeds.

## Current status

- Account identity recorded: YES
- SteamID64 verified from supplied MaFile: YES
- MaFile stored in GitHub: NO (intentional)
- Imported into project Vault: PENDING
- Runtime authentication integrated with Givee runner: PENDING
- Givee Account ID: UNKNOWN / not yet recorded

