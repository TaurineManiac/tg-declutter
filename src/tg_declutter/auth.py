import asyncio
import getpass
from pathlib import Path

import qrcode
from telethon.errors import SessionPasswordNeededError

from .config import ConfigError
from .telegram_client import make_client, session_file_path


def _print_qr(url: str, image_path: Path) -> None:
    code = qrcode.QRCode(border=1)
    code.add_data(url)
    code.make(fit=True)
    print("Scan this QR code with Telegram on your phone:")
    code.print_ascii(invert=True)
    image = qrcode.make(url)
    image.save(image_path)
    print(f"QR image was also saved to: {image_path}")


async def login(home: Path) -> int:
    client = make_client(home)
    await client.connect()
    try:
        if await client.is_user_authorized():
            me = await client.get_me()
            print(f"Already signed in as {me.first_name or ''} (@{me.username or 'no username'})")
            return 0

        qr_login = await client.qr_login()
        qr_path = home / "login_qr.png"
        for attempt in range(1, 5):
            if attempt > 1:
                await qr_login.recreate()
            _print_qr(qr_login.url, qr_path)
            print(f"Attempt {attempt}/4. Waiting for the QR code to be scanned...")
            try:
                user = await qr_login.wait()
            except asyncio.TimeoutError:
                print("QR code expired; generating a new one.")
                continue
            except SessionPasswordNeededError:
                password = getpass.getpass("Telegram cloud password (2FA): ")
                user = await client.sign_in(password=password)

            print(f"Signed in as {user.first_name or ''} (@{user.username or 'no username'})")
            qr_path.unlink(missing_ok=True)
            return 0

        print("Sign-in did not complete: QR codes expired.")
        return 2
    finally:
        await client.disconnect()


async def logout(home: Path) -> int:
    try:
        client = make_client(home)
    except ConfigError as exc:
        print(f"Remote logout is unavailable because credentials are missing: {exc}")
        client = None

    if client is not None:
        await client.connect()
        try:
            if await client.is_user_authorized():
                await client.log_out()
                print("Telegram session was logged out remotely.")
            else:
                print("No authorized local session found.")
        finally:
            await client.disconnect()

    for path in (session_file_path(home), home / "tg-declutter.session-journal", home / "login_qr.png"):
        path.unlink(missing_ok=True)
    print("Local session files were removed.")
    return 0
