# Default application candidates, with evidence

Prepared 2026-12-31. The owner has not chosen the default application set; this is a
survey of what exists on F-Droid for a de-Googled Android TV, so the choice can be made
from evidence rather than memory. **Nothing here is a decision.** Every entry was read from
the F-Droid package page on the date above.

Two candidates matter more than the rest because they close risks already recorded in
[ADR-010](../architecture/ADR-010-degoogled-distribution-and-app-store.md): that F-Droid's
own client is not remote-friendly, and that no home launcher had been chosen.

> **Update 2027-01-01:** the owner supplied the built-in application
> requirements and a new research/selection record is in
> [BUILTIN_APPS.md](BUILTIN_APPS.md). That document supersedes this survey's
> undecided framing; F-Droid Basic 2.0.3, NEXUS Center, Material Files, Aves,
> Open Camera, OpenCalc, KeePassDX and Brave are the current candidates, while
> launcher/default-app choices not listed there remain open.

## Closes a recorded risk: a TV-friendly F-Droid client

| | |
|---|---|
| Package | **`app.flicky`** |
| Name | Flicky — "Unofficial Fdroid client (for Android TV)" |
| Licence | GPL-3.0-or-later |
| Version seen | 4.6.6 (1070), added **2026-12-13** |
| Requirements | Android 6.0+, arm64-v8a build available |
| Note | The author states it also runs on phones but the UI is not optimised for them |

This is the mitigation for "F-Droid's client is built for touch", which ADR-010 records as
the largest usability risk in shipping F-Droid on a remote-only device. It removes the
need to accept a touch UI, at the cost of depending on an unofficial client.

## Closes a recorded risk: a home launcher

| | |
|---|---|
| Package | **`com.tvlauncher`** |
| Name | TV Launcher — "Lightweight, low-RAM Android TV home launcher" |
| Licence | GPL-3.0-or-later |
| Version seen | 1.6.3 |
| What it does | Replaces the stock launcher with a simple app grid, dark UI, low RAM; up to 14 apps, search and filter chips, long-press context menu, optional pinned shortcuts |
| Note | The F-Droid build omits self-update by design |

Explicitly aimed at TV boxes and low RAM, which fits a 6 GiB RK3566 far better than a
phone-oriented launcher scaled up.

## Media clients users are likely to want

| Package | What it is | Licence |
|---|---|---|
| `org.jellyfin.androidtv` | Jellyfin, the free software media system — television client | GPL-2.0-or-later |
| `app.smarttube.fdroid` | Front end for media browsing, TV-oriented | MIT |

Neither needs Google services, so both are compatible with the de-Googling decision. Note
that protected streaming services are still expected to be lost (Widevine), as ADR-010
records.

## Remote and input helpers

Worth knowing about because input support is a hardware problem on this box
([TV input](TV_INPUT_AND_REMOTES.md)):

| Package | What it is | Licence |
|---|---|---|
| `com.atharok.btremote` | Bluetooth remote control for Android TV | GPL-3.0-or-later |
| `com.monuk7735.nope.remote` | Universal IR and Android TV remote, custom remotes, macros | GPL-3.0-only |
| `com.porter.tvremote` | Use a phone browser as the remote | MIT |
| `dev.midnightbeam` | Screen dimmer and warm filter, with phone remote | MIT |

## What still has to be tested on the unit

Every one of these is **unverified on this hardware**. In particular:

1. **Does TV Launcher behave as a default home on this box?** The vendor's own launcher is
   `com.smartbox.launcher`, and some vendor builds lock the default home. The package's
   notes mention an accessibility-based Home key override precisely because some devices
   do lock it — which suggests this is a real problem, not a hypothetical.
2. **Does Flicky install and update through the Privileged Extension?** It must be the
   client paired with the extension described in
   [app store integration](APP_STORE_INTEGRATION.md).
3. **Does the shipped remote drive either of them?** This is the unresolved input question;
   a launcher that cannot be navigated is worthless.
4. **RAM and cold-boot time** against the stock launcher, on this board, with the same
   product policy the repository already requires.

## Not chosen here

The default set remains the owner's decision. This document exists so that decision can be
made from package pages rather than recollection, and so the two risks above are known to
have candidate answers rather than being open-ended.
