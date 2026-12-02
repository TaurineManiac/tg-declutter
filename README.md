# tg-declutter

**A local, open-source tool for decluttering Telegram channels and chats, with safe preview and controlled cleanup.**

**Languages:** English | [Русский](README.ru.md)

> Vibe-coded open-source project.

## What it does

`tg-declutter` helps you review Telegram channels and group chats, build a keep/leave plan, and then leave selected chats in controlled batches.

It is designed around safety:

- scanning and planning never change your account;
- real cleanup requires an explicit `--execute --confirm LEAVE`;
- pinned chats, chats in custom folders, admins and owners are protected by default;
- cleanup runs in batches with delays;
- Telegram FloodWait errors stop the run instead of being bypassed;
- all data stays on your machine.

The tool does **not** delete channels or groups for other people. It only leaves them from your own account.

## Important disclaimer

This project is not affiliated with Telegram.

Automated use of a user account may be rate-limited by Telegram. This tool uses conservative batching and stops on FloodWait, but temporary API restrictions are still possible. Use at your own risk.

## Security model

- No backend.
- No telemetry.
- No bot token.
- API credentials and the Telegram session stay locally on your machine.
- The Telegram session is powerful: it can act as your account. Do not share it, do not commit it, and remove it when you are done.
- QR login is supported. Your cloud password is never printed or stored by this project.

By default, local data is stored in:

```text
~/.tg-declutter
```

On Windows this usually means:

```text
C:\Users\<you>\.tg-declutter
```

You can choose another directory with `--home`, for example:

```powershell
tg-declutter --home D:\my-tg-declutter-data scan
```

Note: `--home` is a global option and must be placed before the command.

## Installation

Python 3.10 or newer is required.

```powershell
python -m venv .venv
.venv\Scripts\activate  # Windows PowerShell
pip install -e .
```

On Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Telegram API credentials

Telethon needs application credentials from Telegram:

1. Open `https://my.telegram.org`.
2. Sign in with your phone number.
3. Open **API development tools**.
4. Create an application.
5. Copy `api_id` and `api_hash`.

Then run:

```bash
tg-declutter init-config
```

Open the printed `.env` path and fill it locally:

```env
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=your_api_hash
```

Do not share these values and do not commit them.

## Usage

### 1. Sign in

```bash
tg-declutter login
```

Scan the QR code in Telegram:

```text
Telegram → Settings → Devices → Link Desktop Device
```

If your account has two-step verification enabled, the CLI will securely prompt for the cloud password in the terminal.

### 2. Scan channels and groups

```bash
tg-declutter scan
```

This is read-only. It creates:

- `scan_latest.json` — machine-readable scan;
- `scan_latest.csv` — spreadsheet-friendly scan;
- `scan_latest.txt` — readable numbered list.

The scan includes channels, supergroups and legacy groups. Private user chats are skipped.

### 3. Build a plan

```bash
tg-declutter plan
```

By default the plan keeps:

- anything in custom Telegram folders;
- pinned chats;
- chats where you are the owner;
- chats where you are an admin.

Archived chats are **not** protected by default. To keep them too:

```bash
tg-declutter plan --keep-archived
```

Manual exclusions use the numbers from `scan_latest.txt`:

```bash
tg-declutter plan --exclude "1,4-8,15,100-120"
```

You can also keep items by keyword, case-insensitively:

```bash
tg-declutter plan --keep-keyword "этаж" --keep-keyword "work"
```

To disable folder or pinned protection explicitly:

```bash
tg-declutter plan --no-keep-folders --no-keep-pinned
```

To allow owner/admin chats to become candidates:

```bash
tg-declutter plan --allow-privileged-cleanup
```

The command writes:

- `plan_keep_latest.txt`;
- `plan_leave_latest.txt`;
- `plan_latest.json`.

Review `plan_leave_latest.txt` before doing anything else.

Important: manual exclusion numbers belong to the scan snapshot used to build the plan. If you run `scan` again, indexes may shift because new messages change the ordering.

### 4. Dry-run cleanup

```bash
tg-declutter leave
```

This performs no changes. It only shows how many items would be processed and writes an execution preview.

### 5. Real cleanup

Start conservatively:

```bash
tg-declutter leave --execute --confirm LEAVE --max-actions 20
```

Default behavior processes at most 20 items per run. To process more, adjust `--max-actions`, `--batch-size`, `--delay` and `--batch-pause` deliberately.

Example:

```bash
tg-declutter leave --execute --confirm LEAVE --max-actions 100 --batch-size 20 --delay 5 --batch-pause 30
```

If Telegram returns FloodWait, the run stops. Wait until the restriction expires before retrying.

### 6. Log out and remove the local session

```bash
tg-declutter logout
```

This revokes the local Telegram session remotely and removes local session files.

## Folder behavior

The scanner reads Telegram dialog filters/folders and protects items that belong to custom folders. It supports explicitly included peers and simple type-based folder rules for groups/channels. Telegram folder semantics can evolve, so always review the generated plan before cleanup.

## What this MVP does not do yet

- no graphical interface yet;
- no interactive checkbox UI yet;
- no cleanup of stale already-left legacy dialogs;
- no account migration or export of chat history.

## Development

Run tests:

```bash
python -m unittest discover -s tests
```

Compile check:

```bash
python -m compileall -q src tests
```

## License

MIT. See [LICENSE](LICENSE).
