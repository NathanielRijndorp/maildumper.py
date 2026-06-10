# maildumper.py

Authenticated IMAP/POP3 mail dumper with a NetExec-style command format.

This script connects to a mail service using valid credentials, lists inbox messages, and/or dumps readable mail into `.eml` files for review.

> This tool is for authorized labs, CTFs, internal assessments, and systems where you have permission to authenticate and access mail.

---

## Features

* Supports IMAP over SSL/TLS
* Supports IMAP with STARTTLS
* Supports plain IMAP
* Supports POP3 over SSL/TLS
* Supports POP3 with STARTTLS
* Supports plain POP3
* Uses NetExec-style arguments:

  * `-t` for target
  * `-u` for username
  * `-p` for password
* Lists inbox message headers
* Dumps full messages as `.eml` files
* Supports custhomas ports
* Supports max message limit
* Supports insecure TLS mode for labs/CTFs

---

## Supported Protocols

```text
imaps         IMAP over SSL/TLS, usually port 993
imap          Plain IMAP, usually port 143
imap-starttls IMAP with STARTTLS, usually port 143
pop3s         POP3 over SSL/TLS, usually port 995
pop3          Plain POP3, usually port 110
pop3-starttls POP3 with STARTTLS, usually port 110
```

---

## Basic Syntax

```bash
python3 maildumper.py -t <target> --proto <protocol> -u '<username>' -p '<password>' <action>
```

Actions:

```text
--dump-inbox    List inbox message headers
--dump-mail     Dump full mail messages as .eml files
```

You can combine both actions:

```bash
python3 maildumper.py -t <target> --proto imaps -u 'thomas' -p 'password' --dump-inbox --dump-mail
```

---

## IMAPS Examples

### List Inbox

```bash
python3 maildumper.py -t 10.10.10.10 --proto imaps -u 'thomas' -p 'password' --dump-inbox --insecure
```

### Dump All Mailboxes

```bash
python3 maildumper.py -t 10.10.10.10 --proto imaps -u 'thomas' -p 'password' --dump-mail --insecure
```

### List Inbox and Dump All Mail

```bash
python3 maildumper.py -t 10.10.10.10 --proto imaps -u 'thomas' -p 'password' --dump-inbox --dump-mail --insecure
```

---

## IMAP STARTTLS Example

```bash
python3 maildumper.py -t 10.10.10.10 --proto imap-starttls -u 'thomas' -p 'password' --dump-mail --insecure
```

---

## Plain IMAP Example

```bash
python3 maildumper.py -t 10.10.10.10 --proto imap -u 'thomas' -p 'password' --dump-mail
```

---

## POP3S Examples

### List POP3 Inbox

```bash
python3 maildumper.py -t 10.10.10.10 --proto pop3s -u 'thomas' -p 'password' --dump-inbox --insecure
```

### Dump POP3 Messages

```bash
python3 maildumper.py -t 10.10.10.10 --proto pop3s -u 'thomas' -p 'password' --dump-mail --insecure
```

---

## POP3 STARTTLS Example

```bash
python3 maildumper.py -t 10.10.10.10 --proto pop3-starttls -u 'thomas' -p 'password' --dump-mail --insecure
```

---

## Plain POP3 Example

```bash
python3 maildumper.py -t 10.10.10.10 --proto pop3 -u 'thomas' -p 'password' --dump-mail
```

---

## Useful Options

```text
-t, --target       Target IP address or hostname
--proto            Protocol: imaps, imap, imap-starttls, pop3s, pop3, pop3-starttls
-u, --username     Username
-p, --password     Password
-P, --port         Override default port
--dump-inbox       List inbox message headers
--dump-mail        Dump full messages as .eml files
-o, --out          Output directory
--max              Maximum messages to process per mailbox
--insecure         Disable TLS certificate verification
```

---

## Default Ports

```text
imaps          993
imap           143
imap-starttls  143
pop3s          995
pop3           110
pop3-starttls  110
```

---

## Output Structure

For IMAP:

```text
mail_dump/
├── INBOX/
│   ├── 0001_seq-1_Subject.eml
│   ├── 0002_seq-2_Subject.eml
│   └── ...
├── Notes/
│   └── ...
├── Important/
│   └── ...
└── Meetings/
    └── ...
```

For POP3:

```text
mail_dump/
└── POP3_INBOX/
    ├── 0001_Subject.eml
    ├── 0002_Subject.eml
    └── ...
```

---

## Grep Interesting Data After Dumping

```bash
grep -RInaE "password|pass|passwd|user|admin|flag|token|key|ssh|private|secret|http|https" mail_dump/
```

---

## View Dumped Messages

```bash
cat mail_dump/INBOX/*.eml
```

Or inspect one file:

```bash
less mail_dump/INBOX/0001_seq-1_Subject.eml
```

---

## CTF / Pentest Workflow

### 1. Confirm Valid Credentials

```bash
python3 maildumper.py -t 10.10.10.10 --proto imaps -u 'thomas' -p 'password' --dump-inbox --insecure
```

### 2. Dump All Mail

```bash
python3 maildumper.py -t 10.10.10.10 --proto imaps -u 'thomas' -p 'password' --dump-mail --insecure
```

### 3. Search for Useful Artifacts

```bash
grep -RInaE "password|creds|ssh|id_rsa|key|token|flag|internal|backup|vpn|admin" mail_dump/
```

### 4. Review Attachments or Message Bodies

```bash
find mail_dump/ -type f -name "*.eml"
```

```bash
less mail_dump/INBOX/<message>.eml
```

---

## Notes

* `--dump-inbox` only lists message headers from the inbox.
* `--dump-mail` saves full readable messages as `.eml` files.
* IMAP can have multiple folders such as `INBOX`, `Notes`, `Meetings`, and `Important`.
* POP3 usually exposes only one mailbox.
* IMAP folders with `0 EXISTS` contain no messages and will be skipped.
* `BODY.PEEK[]` is used for IMAP dumping to avoid marking messages as read.
* Use `--insecure` for CTF/lab targets with self-signed certificates.

---

## Example Commands

```bash
python3 maildumper.py -t 10.129.42.195 --proto imaps -u 'thomas' -p 'password123!' --dump-inbox --insecure
```

```bash
python3 maildumper.py -t 10.129.42.195 --proto imaps -u 'thomas' -p 'password123!' --dump-mail --insecure
```

```bash
python3 maildumper.py -t 10.129.42.195 --proto imaps -u 'thomas' -p 'password123!' --dump-inbox --dump-mail --insecure
```

```bash
python3 maildumper.py -t 10.129.42.195 --proto pop3s -u 'thomas' -p 'password123!' --dump-mail --insecure
```

---

## TL;DR

```bash
python3 maildumper.py -t <target> --proto imaps -u '<username>' -p '<password>' --dump-inbox --insecure
```

```bash
python3 maildumper.py -t <target> --proto imaps -u '<username>' -p '<password>' --dump-mail --insecure
```

```bash
grep -RInaE "password|flag|token|ssh|key|secret|admin" mail_dump/
```
