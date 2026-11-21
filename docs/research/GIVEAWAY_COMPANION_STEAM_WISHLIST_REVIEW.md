# GiveawayCompanion review — Givee / Steam Wishlist

**Date:** 2026-11-18  
**Source:** `longnull/GiveawayCompanion`, MIT licensed, current master reviewed during Stage 16.

## Findings

### 1. Givee verification is browser/DOM based

GiveawayCompanion declares Givee support on `givee.club` and requires an authenticated page identified by:

```text
a[href*="logout"]
```

For Givee task confirmation it looks for:

```text
.event-action-buttons .glyphicon-refresh
```

For each matching verification control it performs a normal DOM click and waits for:

```text
.event-action-checking .glyphicon-refresh
```

to disappear.

The reviewed Givee handler does **not** implement a Givee-specific HTTP/API client and does not expose a stable Givee transport contract.

### 2. Steam Wishlist is handled separately

GiveawayCompanion extracts Steam AppIDs/URLs from Givee task rows and has a dedicated Steam Wishlist implementation.

The reviewed code uses:

```text
POST https://store.steampowered.com/api/addtowishlist
```

with form fields:

```text
sessionid
appid
```

The Steam session ID is obtained from the authenticated Steam store page by reading the page's `g_sessionID` value.

This is evidence that the **Steam action layer** can be separated from the **Givee verification layer**.

### 3. What this means for Givee Steam Cards Collector

The current project architecture remains justified:

```text
Steam action
    ↓
verify Steam state
    ↓
Givee browser verification
    ↓
read Givee result
```

For Wishlist specifically, a future implementation may have two possible Steam action adapters:

1. browser/UI action;
2. direct Steam Wishlist request using a legitimate authenticated browser session.

The second option should not be implemented solely from GiveawayCompanion's code. Before production use, the project must verify the current Steam behavior in its own controlled authenticated session and add tests around the exact response/state transitions.

Givee verification should remain browser-first until a current, authenticated Givee transport contract is independently established.

## What was not found

The reviewed GiveawayCompanion Givee handler does not provide:

- a Givee REST client;
- a documented `/event/check` client;
- a documented `/event/submit/event_action` client;
- a documented `/event/claim_reward` client.

Therefore GiveawayCompanion does **not** solve the current Givee API uncertainty.

## License

The repository is MIT licensed. This document records behavioral findings and does not copy source implementation into the project.
