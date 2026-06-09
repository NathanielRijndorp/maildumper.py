#!/usr/bin/env python3
import argparse
import email
import getpass
import imaplib
import os
import poplib
import re
import ssl
import sys
from pathlib import Path
from email import policy
from email.parser import BytesParser


DEFAULT_PORTS = {
    "imaps": 993,
    "imap": 143,
    "imap-starttls": 143,
    "pop3s": 995,
    "pop3": 110,
    "pop3-starttls": 110,
}


def safe_filename(value: str, max_len: int = 100) -> str:
    value = value.strip() if value else "unknown"
    value = re.sub(r"[^\w.\-() \[\]]+", "_", value)
    return value[:max_len] or "unknown"


def make_ssl_context(insecure: bool = False):
    if insecure:
        return ssl._create_unverified_context()
    return ssl.create_default_context()


def parse_mailbox_name(raw: bytes) -> str:
    """
    Parses common IMAP LIST output.

    Example:
    b'(\\HasNoChildren) "." "Important"'
    b'(\\HasNoChildren) "." INBOX'
    """
    line = raw.decode("utf-8", errors="replace").strip()

    # Capture the last token or quoted mailbox name
    match = re.search(r'\s((?:"(?:\\.|[^"])*")|(?:\S+))$', line)
    if not match:
        return line

    name = match.group(1)

    if name.startswith('"') and name.endswith('"'):
        name = name[1:-1]
        name = name.replace(r"\"", '"').replace(r"\\", "\\")

    return name


def imap_quote(mailbox: str) -> str:
    if mailbox.upper() == "INBOX":
        return "INBOX"
    escaped = mailbox.replace("\\", "\\\\").replace('"', r'\"')
    return f'"{escaped}"'


def get_header_value(raw_msg: bytes, field: str) -> str:
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw_msg)
        return str(msg.get(field, ""))
    except Exception:
        return ""


def connect_imap(target: str, port: int, proto: str, insecure: bool):
    ctx = make_ssl_context(insecure)

    if proto == "imaps":
        conn = imaplib.IMAP4_SSL(target, port, ssl_context=ctx)
    elif proto == "imap-starttls":
        conn = imaplib.IMAP4(target, port)
        conn.starttls(ssl_context=ctx)
    elif proto == "imap":
        conn = imaplib.IMAP4(target, port)
    else:
        raise ValueError(f"Unsupported IMAP protocol: {proto}")

    return conn


def imap_login(conn, username: str, password: str):
    typ, data = conn.login(username, password)
    if typ != "OK":
        raise RuntimeError(f"IMAP login failed: {typ} {data}")


def imap_select(conn, mailbox: str, readonly: bool = True):
    typ, data = conn.select(imap_quote(mailbox), readonly=readonly)

    if typ != "OK":
        # fallback for weird servers
        typ, data = conn.select(mailbox, readonly=readonly)

    return typ, data


def imap_list_mailboxes(conn):
    typ, data = conn.list()
    if typ != "OK":
        raise RuntimeError(f"IMAP LIST failed: {typ} {data}")

    mailboxes = []
    for item in data:
        if item:
            mailboxes.append(parse_mailbox_name(item))

    return mailboxes


def imap_search_all(conn):
    typ, data = conn.search(None, "ALL")
    if typ != "OK" or not data:
        return []
    return data[0].split()


def imap_fetch_full(conn, msg_id: bytes):
    typ, data = conn.fetch(msg_id, "(BODY.PEEK[])")
    if typ != "OK":
        return None

    for item in data:
        if isinstance(item, tuple):
            return item[1]

    return None


def imap_fetch_headers(conn, msg_id: bytes):
    typ, data = conn.fetch(
        msg_id,
        "(BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE MESSAGE-ID)])"
    )

    if typ != "OK":
        return None

    for item in data:
        if isinstance(item, tuple):
            return item[1]

    return None


def imap_dump_mail(args):
    port = args.port or DEFAULT_PORTS[args.proto]
    conn = connect_imap(args.target, port, args.proto, args.insecure)

    print(f"[+] Connected to {args.target}:{port} over {args.proto}")
    imap_login(conn, args.username, args.password)
    print(f"[+] Logged in as {args.username}")

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    if args.dump_inbox:
        mailboxes = ["INBOX"]
    else:
        mailboxes = imap_list_mailboxes(conn)

    print(f"[+] Mailboxes to check: {', '.join(mailboxes)}")

    for mailbox in mailboxes:
        print(f"\n[+] Opening mailbox: {mailbox}")

        typ, data = imap_select(conn, mailbox, readonly=True)
        if typ != "OK":
            print(f"[-] Could not select {mailbox}: {data}")
            continue

        exists = 0
        if data and data[0] and data[0].isdigit():
            exists = int(data[0])

        print(f"    Messages: {exists}")

        if exists == 0:
            continue

        msg_ids = imap_search_all(conn)
        if args.max and len(msg_ids) > args.max:
            msg_ids = msg_ids[:args.max]

        if args.dump_inbox:
            print("    Listing messages:")
            for msg_id in msg_ids:
                raw_headers = imap_fetch_headers(conn, msg_id)
                if not raw_headers:
                    print(f"    [{msg_id.decode()}] <failed to fetch headers>")
                    continue

                subject = get_header_value(raw_headers, "Subject")
                sender = get_header_value(raw_headers, "From")
                date = get_header_value(raw_headers, "Date")

                print(f"    [{msg_id.decode()}] {date} | {sender} | {subject}")

        if args.dump_mail:
            mailbox_dir = outdir / safe_filename(mailbox)
            mailbox_dir.mkdir(parents=True, exist_ok=True)

            for idx, msg_id in enumerate(msg_ids, start=1):
                raw_msg = imap_fetch_full(conn, msg_id)
                if not raw_msg:
                    print(f"    [-] Failed to fetch message {msg_id.decode()}")
                    continue

                subject = safe_filename(get_header_value(raw_msg, "Subject"))
                filename = mailbox_dir / f"{idx:04d}_seq-{msg_id.decode()}_{subject}.eml"

                with open(filename, "wb") as f:
                    f.write(raw_msg)

                print(f"    Saved: {filename}")

    conn.logout()
    print("\n[+] Done.")


def connect_pop3(target: str, port: int, proto: str, insecure: bool):
    ctx = make_ssl_context(insecure)

    if proto == "pop3s":
        conn = poplib.POP3_SSL(target, port, context=ctx)
    elif proto == "pop3-starttls":
        conn = poplib.POP3(target, port)
        conn.stls(context=ctx)
    elif proto == "pop3":
        conn = poplib.POP3(target, port)
    else:
        raise ValueError(f"Unsupported POP3 protocol: {proto}")

    return conn


def pop3_login(conn, username: str, password: str):
    conn.user(username)
    conn.pass_(password)


def pop3_retrieve_message(conn, msg_num: int) -> bytes:
    response, lines, octets = conn.retr(msg_num)
    return b"\r\n".join(lines) + b"\r\n"


def pop3_top_headers(conn, msg_num: int) -> bytes:
    response, lines, octets = conn.top(msg_num, 0)
    return b"\r\n".join(lines) + b"\r\n"


def pop3_dump_mail(args):
    port = args.port or DEFAULT_PORTS[args.proto]
    conn = connect_pop3(args.target, port, args.proto, args.insecure)

    print(f"[+] Connected to {args.target}:{port} over {args.proto}")
    print(f"[+] Server banner: {conn.getwelcome().decode(errors='replace')}")

    pop3_login(conn, args.username, args.password)
    print(f"[+] Logged in as {args.username}")

    count, total_size = conn.stat()
    print(f"[+] Mailbox messages: {count}")
    print(f"[+] Mailbox size: {total_size} bytes")

    msg_nums = list(range(1, count + 1))
    if args.max:
        msg_nums = msg_nums[:args.max]

    if args.dump_inbox:
        print("\n[+] Listing inbox messages:")
        for msg_num in msg_nums:
            try:
                raw_headers = pop3_top_headers(conn, msg_num)
                subject = get_header_value(raw_headers, "Subject")
                sender = get_header_value(raw_headers, "From")
                date = get_header_value(raw_headers, "Date")
                print(f"    [{msg_num}] {date} | {sender} | {subject}")
            except Exception as e:
                print(f"    [{msg_num}] Failed to read headers: {e}")

    if args.dump_mail:
        outdir = Path(args.out) / "POP3_INBOX"
        outdir.mkdir(parents=True, exist_ok=True)

        print("\n[+] Dumping POP3 messages:")
        for msg_num in msg_nums:
            try:
                raw_msg = pop3_retrieve_message(conn, msg_num)
                subject = safe_filename(get_header_value(raw_msg, "Subject"))
                filename = outdir / f"{msg_num:04d}_{subject}.eml"

                with open(filename, "wb") as f:
                    f.write(raw_msg)

                print(f"    Saved: {filename}")
            except Exception as e:
                print(f"    [-] Failed to dump message {msg_num}: {e}")

    conn.quit()
    print("\n[+] Done.")


def main():
    parser = argparse.ArgumentParser(
        description="Authenticated IMAP/POP3 mail dumper. No password brute forcing."
    )

    parser.add_argument("-t", "--target", required=True, help="Target IP or hostname")
    parser.add_argument(
        "--proto",
        required=True,
        choices=["imaps", "imap", "imap-starttls", "pop3s", "pop3", "pop3-starttls"],
        help="Mail protocol"
    )
    parser.add_argument("-u", "--username", required=True, help="Username")
    parser.add_argument("-p", "--password", help="Password")
    parser.add_argument("-P", "--port", type=int, help="Override port")
    parser.add_argument("--dump-mail", action="store_true", help="Dump full messages as .eml files")
    parser.add_argument("--dump-inbox", action="store_true", help="List INBOX message headers")
    parser.add_argument("-o", "--out", default="mail_dump", help="Output directory")
    parser.add_argument("--max", type=int, default=0, help="Max messages per mailbox, 0 = all")
    parser.add_argument("--insecure", action="store_true", help="Disable TLS certificate verification")

    args = parser.parse_args()

    if not args.dump_mail and not args.dump_inbox:
        parser.error("Choose at least one action: --dump-mail or --dump-inbox")

    if not args.password:
        args.password = getpass.getpass("Password: ")

    try:
        if args.proto in ["imaps", "imap", "imap-starttls"]:
            imap_dump_mail(args)
        elif args.proto in ["pop3s", "pop3", "pop3-starttls"]:
            pop3_dump_mail(args)
        else:
            parser.error(f"Unsupported protocol: {args.proto}")
    except KeyboardInterrupt:
        print("\n[-] Interrupted.")
        sys.exit(130)
    except Exception as e:
        print(f"[-] Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()