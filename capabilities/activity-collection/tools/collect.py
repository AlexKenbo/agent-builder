"""Локальная опись файлов и отбор текстовых свидетельств. Вывод JSONL в stdout."""

import argparse
import csv
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path


class FormatError(ValueError):
    """Фиксированная причина ошибки без фрагментов входного файла."""


def emit(**fields):
    print(json.dumps(fields, ensure_ascii=False))


def visible_files(root, counts, *, report_paths):
    """Общий обход для описи и поиска журналов в указанной папке."""
    def report(error):
        counts["errors"] += 1
        if report_paths:
            emit(error=type(error).__name__, path=error.filename)

    for folder, dirs, files in os.walk(root, onerror=report):
        dirs.sort()
        for name in dirs[:] + sorted(files):
            path = Path(folder, name)
            if name.startswith(".") or path.is_symlink():
                counts["excluded"] += 1
                if name in dirs:
                    dirs.remove(name)
            elif name not in dirs:
                yield path


def inventory(root):
    """По именам и метаданным, без открытия файлов."""
    counts = Counter(files=0, excluded=0, errors=0)
    for path in visible_files(root, counts, report_paths=True):
        try:
            stat = path.stat()
            emit(path=str(path.relative_to(root)), size=stat.st_size, mtime_ns=stat.st_mtime_ns)
            counts["files"] += 1
        except OSError as error:
            counts["errors"] += 1
            emit(error=type(error).__name__, path=error.filename)
    emit(root=str(root), summary=dict(counts))
    return int(bool(counts["errors"]))


def initial_cwd(path):
    """Только первая запись журнала. Не ищем имя проекта в репликах."""
    limit = 1024 * 1024
    with path.open("rb") as handle:
        raw = handle.readline(limit + 1)
    if not raw or len(raw) > limit:
        return None
    event = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(event, dict):
        return None
    if event.get("type") == "session_meta":
        event = event.get("payload")
    elif event.get("type") not in ("user", "assistant"):
        return None
    if isinstance(event, dict):
        cwd = event.get("cwd")
        if isinstance(cwd, str) and cwd.strip():
            return cwd
    return None


def sessions(root, project):
    """Выводим только относительные пути совпадений и общий счёт."""
    counts = Counter(files=0, hits=0, other=0, unknown=0, excluded=0, errors=0)
    for path in visible_files(root, counts, report_paths=False):
        if path.suffix.lower() != ".jsonl":
            continue
        counts["files"] += 1
        try:
            cwd = initial_cwd(path) if path.is_file() else None
        except (ValueError, RecursionError):
            cwd = None
        except OSError:
            counts["errors"] += 1
            continue
        if cwd is None:
            counts["unknown"] += 1
        elif cwd == project:
            counts["hits"] += 1
            emit(path=str(path.relative_to(root)))
        else:
            counts["other"] += 1
    emit(summary=dict(counts))
    return int(bool(counts["errors"] or counts["unknown"]))


def active_branch(data, chat_id):
    """Возвращает только предков выбранного ответа, в порядке диалога."""
    if isinstance(data, list):
        if not chat_id:
            raise FormatError("chat-id-required")
        matches = [c for c in data if chat_id in (c.get("id"), c.get("conversation_id"))]
        if len(matches) != 1:
            raise FormatError("chat-not-unique-or-missing")
        data = matches[0]
    if chat_id and chat_id not in (data.get("id"), data.get("conversation_id")):
        raise FormatError("wrong-chat")
    nodes = data["mapping"]
    key = data["current_node"]
    if not key:
        raise FormatError("missing-current-node")
    branch = {}
    while key is not None:
        if key in branch:
            raise FormatError("branch-cycle")
        node = nodes[key]
        branch[key] = node["message"]
        key = node["parent"]
    for key in reversed(branch):
        yield key, branch[key]


def message_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p["text"] for p in content if isinstance(p, dict)
                         and p.get("type") in ("text", "input_text", "output_text"))
    return ""


def agent_message(event):
    # Не дублируем response_item вторичными событиями журнала.
    if event.get("type") == "response_item":
        msg = event["payload"]
        if msg.get("type") != "message":
            return None
    elif event.get("type") in ("user", "assistant") and "message" in event:
        msg = event["message"]
    else:
        msg = event
    role = msg.get("role")
    if role not in ("user", "assistant") or msg.get("recipient", "all") != "all":
        return None
    if msg is event and "at" in msg and "text" in msg and "content" not in msg:
        # Повторный разбор выбранных реплик из --excerpt.
        return message_text(msg["text"]), dict(role=role)
    return message_text(msg["content"]), dict(role=role, time=event.get("timestamp"))


def entries(kind, lines, chat_id):
    if kind == "text":
        for line in lines:
            yield line.rstrip("\r\n"), {}
    elif kind == "csv":
        for row in csv.reader(lines, strict=True):
            yield "\t".join(row), {}
    elif kind == "agent":
        for line in lines:
            try:
                yield agent_message(json.loads(line))
            except (ValueError, KeyError, TypeError, AttributeError):
                yield "invalid"
    else:
        data = json.loads("".join(lines))
        if kind == "chatgpt":
            for key, msg in active_branch(data, chat_id):
                if (not msg or msg["author"]["role"] not in ("user", "assistant")
                        or msg.get("recipient", "all") != "all"
                        or msg.get("metadata", {}).get("is_visually_hidden_from_conversation")
                        or msg["content"]["content_type"] not in ("text", "multimodal_text")):
                    yield None
                    continue
                text = "\n".join(p for p in msg["content"]["parts"] if isinstance(p, str))
                yield text, dict(id=key, time=msg.get("create_time"), role=msg["author"]["role"])
        elif kind == "telegram":
            if not isinstance(data["messages"], list):
                raise FormatError("expected-messages")
            for msg in data["messages"]:
                if msg.get("type") != "message":
                    yield None
                    continue
                text = msg["text"]
                if isinstance(text, list):
                    text = "".join(p if isinstance(p, str) else p["text"] for p in text)
                yield text, dict(id=msg["id"], time=msg.get("date"), reply=msg.get("reply_to_message_id"))
        elif kind == "slack":
            if not isinstance(data, list):
                raise FormatError("expected-array")
            for msg in data:
                if msg.get("type") != "message" or msg.get("subtype") in ("message_deleted", "message_changed"):
                    yield None
                    continue
                yield msg.get("text", ""), dict(id=msg["ts"], time=msg["ts"], reply=msg.get("thread_ts"))


def day(value):
    """Календарный день из ISO или день UTC для Unix time."""
    if isinstance(value, str) and value[4:5] == "-":
        return date.fromisoformat(value[:10])
    return datetime.fromtimestamp(float(value), timezone.utc).date()


def write_excerpt(path, records):
    """Новый локальный файл для проверки владельцем, без путей и служебных полей."""
    data = bytearray()
    for record in records:
        fields = {k: record[k] for k in ("at", "role", "text") if k in record}
        data.extend((json.dumps(fields, ensure_ascii=False) + "\n").encode("utf-8"))
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as out:
        out.write(data)


def collect(path, args):
    source = str(path)
    counts = Counter(records=0, readable=0, hits=0)
    digest = hashlib.sha256()
    selected = []

    def lines(handle):
        for raw in handle:
            digest.update(raw)
            yield raw.decode("utf-8-sig")

    try:
        if path.is_symlink() or not path.is_file():
            raise FormatError("expected-file")
        with path.open("rb") as handle:
            for n, result in enumerate(entries(args.kind, lines(handle), args.chat), 1):
                counts["records"] += 1
                if result == "invalid":
                    counts["invalid"] += 1
                    continue
                if result is None:
                    counts["omitted"] += 1
                    continue
                text, meta = result
                if not isinstance(text, str) or not text.strip():
                    counts["no_text"] += 1
                    continue
                counts["readable"] += 1
                if args.since or args.before:
                    try:
                        when = day(meta.get("time"))
                    except (ValueError, TypeError, OverflowError, OSError):
                        counts["undated"] += 1
                        continue
                    if (args.since and when < args.since) or (args.before and when >= args.before):
                        counts["outside"] += 1
                        continue
                if args.at and n not in args.at:
                    continue
                if args.match and not any(word.casefold() in text.casefold() for word in args.match):
                    continue
                counts["hits"] += 1
                if args.text or args.excerpt:
                    meta["text"] = text
                record = dict(source=source, at=n, **{k: v for k, v in meta.items() if v is not None})
                if args.expect_sha256:
                    selected.append(record)
                else:
                    emit(**record)
    except (OSError, ValueError, KeyError, AttributeError, TypeError, csv.Error, RecursionError) as error:
        # Не выводить ошибочную строку, ключи или другие части исходника.
        reason = str(error) if isinstance(error, FormatError) else type(error).__name__
        emit(source=source, summary=dict(counts), error=reason)
        return 1
    # При возврате по номеру не раскрывай другую реплику из изменившегося файла.
    if args.expect_sha256 and args.expect_sha256.lower() != digest.hexdigest():
        emit(source=source, error="source-changed")
        return 1
    if args.excerpt:
        if {r["at"] for r in selected} != set(args.at):
            emit(error="selection-incomplete", summary=dict(counts))
            return 1
        if counts["invalid"] or counts["undated"]:
            emit(error="incomplete-scan", summary=dict(counts))
            return 1
        try:
            write_excerpt(args.excerpt, selected)
        except (OSError, UnicodeError) as error:
            emit(error=type(error).__name__)
            return 1
    else:
        for record in selected:
            emit(**record)
    if counts["records"] and not counts["readable"]:
        counts["no_readable_records"] = 1
    emit(source=source, summary=dict(counts), sha256=digest.hexdigest())
    return int(bool(counts["invalid"] or counts["undated"] or counts["no_readable_records"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="kind", required=True)
    listing = modes.add_parser("inventory", help="опись одной папки без чтения содержимого")
    listing.add_argument("folder", type=Path)
    logs = modes.add_parser("sessions", help="поиск журналов JSONL по первой записи каждого файла")
    logs.add_argument("folder", type=Path, help="папка с журналами, включая подпапки")
    logs.add_argument("--project", required=True, help="точное значение cwd проекта в журнале")
    for kind in ("text", "csv", "agent", "chatgpt", "telegram", "slack"):
        mode = modes.add_parser(kind)
        mode.add_argument("files", nargs="+", type=Path)
        select = mode.add_mutually_exclusive_group(required=True)
        select.add_argument("--match", action="append", help="любая из подстрок, можно повторять")
        select.add_argument("--at", type=int, action="append", help="номер записи с 1, можно повторять")
        select.add_argument("--all", action="store_true", help="все текстовые записи")
        output = mode.add_mutually_exclusive_group()
        output.add_argument("--text", action="store_true", help="показать также содержимое записей")
        output.add_argument("--excerpt", type=Path, help="новый файл JSONL с текстом выбранных записей, требует --at и --expect-sha256")
        mode.add_argument("--expect-sha256", help="сверить файл перед выдачей записей по --at")
        if kind == "chatgpt":
            mode.add_argument("--chat", help="ID одного диалога, обязателен для списка")
        if kind not in ("text", "csv"):
            mode.add_argument("--since", type=date.fromisoformat, help="с даты YYYY-MM-DD включительно")
            mode.add_argument("--before", type=date.fromisoformat, help="до даты YYYY-MM-DD исключительно")
    parser.set_defaults(chat=None, since=None, before=None)
    args = parser.parse_args()
    if args.kind in ("inventory", "sessions"):
        if args.folder.is_symlink() or not args.folder.is_dir():
            emit(error="expected-directory", root=str(args.folder))
            return 1
        if args.kind == "inventory":
            return inventory(args.folder)
        if not args.project.strip():
            parser.error("Укажи рабочий каталог проекта.")
        return sessions(args.folder, args.project)
    if args.since and args.before and args.since >= args.before:
        parser.error("Нужен непустой период.")
    if args.at and min(args.at) < 1:
        parser.error("Нумерация начинается с 1.")
    if args.excerpt and args.expect_sha256 is None:
        parser.error("Для --excerpt укажи --at и --expect-sha256 из предварительного отбора.")
    if args.expect_sha256 is not None and (not args.at or len(args.files) != 1
                                           or len(args.expect_sha256) != 64):
        parser.error("Для --expect-sha256 укажи SHA-256, один файл и номера через --at.")
    if args.match and not all(s.strip() for s in args.match):
        parser.error("Пустая поисковая строка.")
    return max(collect(path, args) for path in args.files)


if __name__ == "__main__":
    sys.exit(main())
