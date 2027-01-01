# Who Sings That? v1.1.0 · January 1, 2027

## Listen on wxclock

On the home LAN or with Tailscale connected, open the
[music player](https://wxclock-ts.tail0ef8e2.ts.net/) in Firefox on Android.
Choose **Install** from the browser menu and add the icon. Launch from the
home screen and sign in with your approved Google account. Use a fresh
installation if you removed the evaluation app. Desktop browsers can use
the same link directly. An open tab can retain older code until reopened.

Pick a collection, playlist (including composites), artist or search result.
Search ignores case and accents. Choosing a song starts its artist queue
with that recording. Press Play. Choose Sequential, Shuffle or Least Recently
Heard. Repeat All refreshes membership on each pass. Repeat One replays
the song. The queue and position restore paused in the same browser profile.
Clearing site storage can lose them. There is no offline music cache or
cross-device continuation.

Tap a thumb again to clear a rating. New queues skip disliked songs by
default. Ratings, preferences, play counts and last-played times are personal.
A play normally counts once after 30 seconds of listening. Shorter tracks
need natural completion with at least 90% heard. Seeking adds no credit.
Game audio and previews do not count. Keep separate browser profiles on
shared devices. Android Chrome locked playback is outside acceptance.
Healthy-signal cellular streaming remains to be observed.

## Administration and upgrades

[Administration](https://wxclock-ts.tail0ef8e2.ts.net/admin) requires an
authorized administrator. The old [bookmark](http://wxclock-ts:8000/admin)
redirects there. Charlie can use **Music Player Listeners** to approve
accounts, rename listeners, revoke sessions or disable access. Val has
listening access only. Sign out on shared devices. Sessions expire after
30 days idle or 90 days total. Revocation applies on the next request.
Already delivered audio can still play. [Gameplay](http://wxclock.local:8000/)
and game invitations continue without Google.

Upgrade with a verified stopped backup and the [operator procedure](wst-mp04.md#later-installation-and-recovery).
Schema 0005_player starts with fresh grants at bootstrap. No experimental
data is imported. Removing catalog records can discard associated personal
data. Keep music sync separate from maintenance. See the
[recovery guide](wxclock-recovery.md#player-rollback-decision) before rollback.
