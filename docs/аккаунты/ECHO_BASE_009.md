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
- Imported into project Vault: YES — local encrypted Vault import completed on 21.11.2026
- Vault Object ID: `715c1038633015992824fecad1c617ee`
- Runtime authentication integrated with Givee runner: NO — the current runner uses only a dedicated browser profile and does not yet read Vault account records
- Givee Account ID: UNKNOWN / not yet recorded



## Vault implementation status — 21.11.2026

The local import/unlock round-trip completed successfully with the existing CLI. The encrypted Vault is kept in the Git-ignored runtime area; neither the MaFile nor plaintext secret fields were written to the repository.

The import confirms the local Vault account record only. It does not authenticate Steam or Givee: the current browser runner has no Vault-to-runtime-authentication integration.

Expected local command:

givee-collector vault-import-mafile <path-to-echo_base_009.mafile> <path-to-vault>

The command asks for the Vault master password interactively and does not accept it as a command-line argument.
