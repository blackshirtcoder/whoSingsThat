# Assignment B1 — GUI harmonization inventory

Source review against clean master at `492152a`, matching the local `origin/master` ref. Assignment A is accepted. The baseline is application v0.3.0, Administration assets v45, production assets v27, Audio Test entry point v1, and Alembic head `0012_scoring_snapshots`. The accepted 1,185 Python and 129 JavaScript results are recorded in PROJECT.md. This review used source and existing acceptance records only.

## Ordinary actions

[Administration's accepted convention](../PROJECT.md#6010-administrative-playlist-management-increment-6a) uses gold with dark text, lighter hover, darker press, muted disabled, and a visible keyboard outline. [Production](../src/who_sings_that/web/static/production.css) already provides those states on filled buttons using its own golds and muted blue disabled fill. Its outlined buttons share the disabled and gold focus states but use blue for rest, hover, and press. Retain the production gold palette, dark-theme disabled treatment, focus ring, dimensions, spacing, and responsive sizing. Keep Administration's existing palette and states. [Audio Test](../src/who_sings_that/web/static/audio-test.css) sizes native buttons and lets the browser supply their visual states in light and dark modes.

| Screen or dialog | Current controls | Recommended presentation |
| --- | --- | --- |
| Connect and room entry | Filled Connect to Game / Connecting…, Continue, Create Game, Join Game, Change Player, Please Wait…, Cancel — Return to Game. Outlined Scoring Guide. | Keep filled actions and pending states. Fill the entry Scoring Guide button. |
| Lobby and active room | Filled Controls, Invite Players icon and Start Game / Starting…. Outlined End Game opener. | Keep filled actions and icon dimensions. Fill End Game opener. |
| Active round, Songmaster | Filled Play Song / Finish Game and Skip This Song. Buzzer, reveal and scoring listed below. | Keep filled progression and recovery actions. |
| Game Over | Filled Close Game for Songmaster. | Keep gold. |
| Shared Player Controls | Filled Back to Lobby / Back to Game, Test Speaker, Change Player and Disconnect…. | Keep gold. Keep music and interface-sound checkboxes as preference controls. |
| Songmaster Controls | Filled Prepare Selected Playlist Again, Playback Settings disclosure, form Cancel and Save Settings, Transfer Songmaster and Discard Game. Outlined Restore Factory Defaults. | Keep filled actions, including both confirmation openers. Fill Restore Factory Defaults. Keep playlist search and choices, settings fields and recipient selector in their existing roles. |
| Speaker-check sheet | Filled I Heard It. Outlined Play Again and Cancel. | Fill Play Again and Cancel. Retain the full-width acknowledgement and the paired layout below it. |
| Shared confirmation sheet | Transfer and settings warnings use filled execution and outlined Go Back / Cancel. End, discard and disconnect use outlined execution and filled Cancel. | Fill every Go Back / Cancel action. Keep transfer and settings execution filled. See individual execution recommendations below. |
| Playlist Eligibility and No Music Output Ready | Filled Understood in both. | Keep gold. |
| Invite Players and Scoring Guide dialogs | Filled Close in both. | Keep gold. |
| Sound issue | Filled Try Sound Again in the sound issue panel. | Keep gold and preserve the panel and its behavior. |
| Audio Test, connection and identity | Native Connect, Disconnect, Create Game and Join Game. | Apply gold states to ordinary actions if included by the architect. See direct disconnect below. |
| Audio Test, authoritative game and browser audio | Native Start Game, Play Song / Finish Game, Acknowledge Prepare Failure, End Game, Discard Game, Close Game, Enable audio on this device and Disable local audio. Native buzz, reveal and scoring controls. | Apply theme-adapted gold states to ordinary actions if included. Keep immediate hazardous commands and diagnostic gameplay controls as described below. Retain the harness layout, system color scheme and native fields. |
| Administration workspaces, dialogs and Song Preview | Shared gold for ordinary workspace and dialog actions. Preview Play/Pause, Stop and Mute/Unmute inherit gold from Administration. Established navigation, sorting and utility treatments. | Use as reference. Keep existing controls and states. |

## Destructive and disruptive actions

Gold applies to workflow openers. Red is proposed solely for the final production **Discard Game** button, subject to owner approval. Existing gold Cancel placement and the keyboard and dismissal behavior of each confirmation stay in effect.

| Action | Opener and execution today | Recommendation and reason |
| --- | --- | --- |
| Production Discard Game | Gold opener in Songmaster Controls → outlined Discard Game. | Gold opener, red execution if approved. Discards the current game and its scores. Saved playlists are retained. |
| Production End Game | Outlined opener in the active room → outlined End Game. | Gold opener and execution. Ends play early and forfeits any unresolved round, but saves final standings. Preserve the confirmation and Cancel-first focus. |
| Production Disconnect | Gold Disconnect… → outlined Disconnect for either role. | Gold opener and execution. Disconnects this device, preserves identity and points, and may transfer Songmaster through normal recovery. Preserve role-specific wording and dismissal. |
| Transfer Songmaster | Gold opener → gold Transfer Songmaster. | Keep both gold. Hands over control immediately while preserving scores and setup. Keep existing recipient and permission checks. |
| Save Settings with an eligibility or long-offset warning | Gold Save Settings → gold Save Settings if server requests confirmation. | Keep both gold. The accepted warning conveys the consequences for future playback and eligible songs. |
| Restore Factory Defaults and settings Cancel | Outlined Restore Factory Defaults loads values into the form. Gold Cancel closes the edit. | Gold for both. Restoring fills a draft, and saving is a separate action. Cancel can abandon unsaved local edits. |
| Change Player | Gold opener → gold Change Player submit on the identity form. | Keep both gold. Changes the identity on this device when allowed. Keep the separate return action and validation. |
| Playlist selection / Prepare Selected Playlist Again | Radio selection or direct gold reprepare, gated by game state. | Keep the radio treatment and gold reprepare. Updates the prepared selection before play. |
| Start Game, Finish Game, Close Game, Skip This Song | Direct gold commands. | Keep gold. Start commits game setup, Finish completes an exhausted deck, Close releases the finished session after history is saved, and Skip advances past a failed preparation. Preserve availability gates. |
| Speaker-check Cancel and turning off music | Outlined Cancel in the check; native preference checkbox in Controls. | Gold Cancel, preserve the checkbox. Device output availability can change. |
| Reveal Answer, score selection, Accept Score and Save Correction | Direct, specialized gameplay controls. | Preserve. These affect round progression or points and belong to the existing adjudication workflow. |
| Audio Test End Game and Discard Game | Direct native actions issuing the same lifecycle commands without production confirmation. | Retain native diagnostic styling. A red confirmation treatment would imply a workflow the harness does not have. |
| Audio Test Disconnect, Close Game, Finish Game, Acknowledge Prepare Failure and Disable local audio | Direct native actions, gated by connection and projected state as applicable. | Keep diagnostic Disconnect native. Use ordinary gold for the other actions if harness styling is approved. They close a completed room, finish normally, acknowledge a failed song, or change local output. |
| Administration playlist deletion, saved-playlist overwrite, draft/settings discard, rebuild, catalog mutations and portable import replacement | Gold entry points and accepted red final actions. Catalog replacement without original deletion, relocation, and import without replacement use gold. Draft membership removal, staging import conflict choices and maintenance cancellation also use ordinary styling. | Preserve accepted Administration treatments. Rebuild, catalog deletion/conflict resolution and import overwrite already distinguish final execution. |

## Intentional exceptions

- Keep **Buzz In!** full width with its dedicated large target and existing available, unavailable and pending states. Keep **Reveal Answer**, scoring radio cards, **Accept Score**, the **Correct Score** disclosure and chooser, **Save Correction**, and the live score readout. Their affordances and enablement reflect round state.
- Keep the transparent scoreboard information icon as a contextual control with its existing blue hover/press and gold focus. The separate entry **Scoring Guide** is an ordinary text button. Keep playlist radio rows, preference checkboxes, navigation links, selectors, status indicators and the scoring graph in their established roles. Keep Administration's mode selectors, breadcrumb controls, sorting controls and copy icons.
- Preserve message placement, appearance, timing, severity and dismissal in both interfaces. A wording correction in a message changes only its text.

## Terminology findings

The first table covers concrete departures from approved vocabulary or visible mismatches between equivalent actions. The strings are shown as rendered, with placeholders where data varies.

| Location | Current | Proposed |
| --- | --- | --- |
| Administration reconciliation/rebuild progress, `admin-maintenance.js` | “Enumerating recordings…” / “Inspecting recordings…” / “Recordings discovered” | “Enumerating files…” / “Inspecting files…” / “Files discovered” |
| Reconciliation results, `admin-maintenance.js` | “Recordings examined” / “Unchanged recordings” / “Updated recordings” / “Relocated recordings” / “New recordings” / “Total catalog recordings” | “Songs examined” / “Unchanged songs” / “Updated songs” / “Relocated songs” / “New songs” / “Total catalog songs”. Section 61.12 specifies “Songs examined” for reconciliation. The separate rebuild field “Physical files inspected” already names the physical count. |
| Maintenance result problem counts, `admin-maintenance.js` | “Missing recording” / “Duplicate recording” | “Missing file” / “Duplicate song”, matching Catalog Problems. |
| Catalog Songs search help, `admin.html` | “Media problems includes recordings marked missing, inaccessible, or invalid.” / “A song must satisfy all active filters. For example, choose **Rock** in Directory and **Media problems** in Status to find recordings with media problems in Rock and its subfolders.” | “The Media problems filter includes songs with missing, inaccessible, or invalid files.” / “A song must satisfy all active filters. For example, choose **Rock** in Directory and **Media problems** in Status to find songs with media problems in Rock and its subfolders.” |
| Song Details empty membership, `admin-catalog.js` | “This recording is in no playlists.” | “This song is in no playlists.” |
| Song Details request for a removed entry, `web/admin.py` | “The requested catalog track no longer exists.” | “The requested catalog record no longer exists.” |
| Audio Test playlist choices, `audio-test.js` | “{playlist name} ({count} tracks)” | “{playlist name} ({count} song)” for one, “{playlist name} ({count} songs)” otherwise. |
| Audio Test initial playback label, `audio-test.html` | “Play Next / Finish” before JS sets “Play Song” or “Finish Game” | “Play Song” initially, retaining the live switch to “Finish Game”. |
| Audio Test identity and round actions, `audio-test.html` | “Connect” / “Acknowledge Prepare Failure” / “Buzz” / “Reveal” | “Connect to Game” / “Skip This Song” / “Buzz In!” / “Reveal Answer”, matching the equivalent production actions. Keep diagnostic operation names in the event log. |
| Production Restore Factory Defaults, Playback Settings form | “Restore Factory Defaults” | “Load Factory Defaults”. Accurately names the form-only action before Save Settings. |

Use **Songmaster** for the named role and **player** for participants. Shared/player-only and Songmaster-only surfaces already follow this distinction. Playlist names are user data. Keep **direct**, **included**, **resolved**, and **eligible** where they describe distinct membership or gameplay counts, and retain **file** for physical media and portable playlist files. Field names, enums, error codes, IDs, protocol operations, and diagnostic facts retain their technical vocabulary. Catalog Problems displays stored fingerprint diagnostics verbatim. Their technical references to recordings can stay under Section 61.12.

Optional copy cleanup for owner review:

| Location | Current | Proposed |
| --- | --- | --- |
| Production confirmation openers | “End Game”, “Discard Game”, “Transfer Songmaster” | “End Game…”, “Discard Game…”, “Transfer Songmaster…” on openers only, following “Disconnect…” and distinguishing the immediate confirmation buttons. |
| Administration Catalog Songs mutation openers | “Replace in Playlists”, “Delete Songs” | “Replace in Playlists…”, “Delete Songs…” on openers only, following “Delete…” in Playlists. |
| Administration main Playlists and Game History toolbar refresh | “Refresh” | “Refresh Table”, matching Catalog Songs and Catalog Problems. Keep “Refresh Source” for the distinct source-browser operation. |
| Administration editor recovery and retry buttons | “Retry loading”, “Check saved state…”, “Retry count” | “Retry Loading”, “Check Saved State…”, “Retry Count”, consistent with action labels such as “Retry Resolution”. |
| Audio Test local audio actions | “Enable audio on this device”, “Disable local audio” | “Enable Local Audio”, “Disable Local Audio”. The diagnostic uses its own audio authorization flow. |
| Production scoreboard information icon | Accessible name “How Scoring Works” | “Scoring Guide”, matching the entry action and dialog heading. |

Use the single ellipsis character for pending text and, where approved, actions requiring further input or confirmation. Final action labels use no ellipsis. Keep question marks in confirmation titles and sentence punctuation in explanatory copy. The existing split between title-style button labels and sentence-style status or prose is appropriate.

## Implementation and verification

1. **B2 — ordinary button states.** Apply the filled treatment to the outlined ordinary actions and End Game opener. Keep the filled production palette and focus states where they already conform. In the shared sheet, select presentation independently of the flags that currently govern focus trapping, inert background, Escape, backdrop dismissal and focus restoration. Verify each execution style resets when the sheet is reused. Include the Audio Test ordinary-action subset only if the architect approves applying the product convention to the developer harness.
2. **B3 — approved confirmation treatment and wording.** Obtain the owner's visual approval for red Discard Game and for promoting End Game and Disconnect executions to gold. Review the loss-of-progress distinction at the actual mobile sheet. Apply concrete wording corrections and any approved optional copy in a separate change from style. Obtain architect review of the outcome-label wording, especially “Songs examined”, which retains the existing physical-inspection denominator, and confirm the presentation-only scope.

The concrete state gaps are outlined secondary actions and the native Audio Test appearance if the harness enters implementation scope. The palette and control geometry differences between the production and Administration themes are intentional. Optional label refinements are listed separately from the vocabulary corrections. No additional behavior defect was established by the source inventory.

Use the targeted production UI and Audio Test JS tests, production/Administration asset-serving checks, and relevant maintenance, catalog and modal tests when implementing. Exercise the production browser regression runner and a focused Administration copy pass using isolated temporary databases, generated media, and disposable browser profiles. Record actual browser products and versions and the automation-tool version. Check both roles at 360×640 and desktop widths, and verify Audio Test in light and dark modes if included. Verify normal, hover, press, disabled and keyboard focus states, touch targets, sizing, wrapping and overflow, including longer labels. Check Tab/Shift+Tab, Enter, Space, Escape and each existing backdrop policy, initial and return focus, pending disablement, duplicate-submit prevention, role changes and stale authorization while a sheet is open. Confirm end, discard, close, transfer and disconnect produce their existing outcomes, and verify buzzer, reveal, scoring, speaker check, and message severity, position, timing and dismissal against the accepted baseline. Check versioned asset references together if a later increment changes static files.

B1 ran no application, launched no browser, and ran no regression suite. Runtime presentation remains to be verified with the implementation.
