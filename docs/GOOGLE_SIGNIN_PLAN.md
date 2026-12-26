# Google Sheets sign-in: recommendation (DEF-007), revised 10 Dec 2026

Nothing has been changed: no project created, nothing published, your portfolio is untouched, no credentials revoked. Each step below waits for your approval.

## Recommendation: a new **Personal mode** project (replaces the earlier "publish the External app" plan)

You're the only user of Jarvis, and that's exactly what Google's Personal mode is for. It's simpler and safer than publishing:

| | **A. New Personal mode project (recommended)** | B. Publish the existing External project | (today) External + Testing |
|---|---|---|---|
| Who can sign in | Only the Google account that created it (yours); any other account gets `client_user_mismatch` | Anyone with the client (you'd still be the only one) | Listed test users |
| 7-day sign-in expiry | **No** | No (after signing in again) | **Yes** (yours ends ~16 Dec) |
| Google verification | Not required | Not required under 100 users | Not required |
| "Unverified app" warning | **None** for your own account | Shown at every sign-in (click through) | Shown |
| Branding, homepage, public privacy page | **Not needed** (no branding verification) | Needed in practice (the Publish button reportedly stays disabled until branding is filled in) | Not needed |
| Portfolio change | **None** | Privacy page on your portfolio | None |
| Can be changed later | Personal can never become External/Internal (only matters if you share Jarvis one day; then you'd make another project) | Yes | Yes |
| Work | ~10 min: new project, enable 2 APIs, new Desktop client | ~15 min + privacy page | — |

**Why A is safer:** the app can only ever be authorised by your own account; there's no public app listing or consent screen for anyone else; and you don't publish a page about it.

## Scopes (unchanged, minimum)

- `spreadsheets`: read and write the sheets you allow. Jarvis's own Read / Edit / Off / Not set levels still decide, per sheet.
- `drive.metadata.readonly`: file **names only**, used just to list your sheets. Its "restricted" label doesn't matter in Personal mode (no verification). If you'd rather not grant it, Jarvis can work from sheet links you paste instead (a small change, only if you approve it).
- Nothing new is added. In particular, **not** full Drive access.

## Compatibility with Jarvis

- The sign-in code already loads a Desktop OAuth client from its JSON (Settings → Google Sheets → Sign in → pick the file), so a Personal-mode Desktop client works without code changes.
- If the Personal-mode dialog gives only the Client ID and secret, not a JSON download, a tiny Settings change would let you paste them instead (needs your approval). The secret is shown **once**: copy it immediately.
- Per-sheet access levels, approval cards, read-back checks and Sign out = revoke are all unchanged. The sheet access list is stored by sheet, so it carries over.

## Credential migration (when you approve)

1. **You:** open Google Auth Platform's **Personal mode** onboarding page, signed in as swethak9591@gmail.com. It creates `personal-mode-app` (or pick a project). Choose application type **Desktop app** and accept the terms.
2. **You:** save the Client ID / secret (download the JSON if offered). Then in that project's API Library, enable **Google Sheets API** and **Google Drive API** if the page says it couldn't.
3. **Jarvis:** Settings → Google Sheets → **Sign out** (revokes the old Testing-mode sign-in), then **Sign in** with the new client file. Your sheet access list stays.
4. **Me:** switch off the Testing-expiry note (`google_oauth_testing: false`), and recycle the old client JSON if you still have it.
5. **Later, your choice:** delete or keep the old `jarvis-517216` project. If you keep it, it's harmless, but its test sign-in is gone.

## Policies that still apply

- Google's API Services User Data Policy applies whether or not an app is verified. For Jarvis that means: use sheet data only for what you ask, keep it on your PC, send content to the AI service only as part of your request, and store the sign-in encrypted (already the case).
- Google sends project notices to the contact email, so keep it current.
- A public privacy page isn't required for Personal mode, because there's no branding or verification step that asks for one.

## Your decision needed

Approve **A** (or B / stay as is). Until then nothing changes, and the current sign-in ends around 16 Dec.
