"""Проверки на вымышленных материалах, без обращений к аккаунтам."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("collect.py").resolve()


class CollectionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def save(self, name, value):
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        (self.root / name).write_text(text, encoding="utf-8")

    def run_tool(self, *args, status=0):
        proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.root,
                              encoding="utf-8", capture_output=True)
        self.assertEqual(proc.returncode, status, proc.stderr + proc.stdout)
        self.assertNotIn("ЛИЧНОЕ", proc.stdout + proc.stderr)
        return [json.loads(line) for line in proc.stdout.splitlines()]

    def test_inventory(self):
        (self.root / "сметы").mkdir()
        self.save("сметы/новая.md", "ЛИЧНОЕ")
        self.save(".скрыт", "")
        (self.root / "ссылка").symlink_to(self.root, target_is_directory=True)
        item, report = self.run_tool("inventory", ".")
        self.assertEqual(item["path"], "сметы/новая.md")
        self.assertEqual(report["summary"], dict(files=1, excluded=2, errors=0))
        self.run_tool("inventory", "ссылка", status=1)

    def test_sessions_by_directory_not_message(self):
        project = "/work/сметы"
        (self.root / "май").mkdir()
        header = {"type": "session_meta", "payload": {"cwd": project, "id": "ЛИЧНОЕ"}}
        self.save("май/a.jsonl", json.dumps(header) + "\n{повреждённая следующая строка")
        self.save("b.jsonl", {"type": "user", "cwd": project, "message": {"content": "ЛИЧНОЕ"}})
        self.save("ЛИЧНОЕ.jsonl", {"type": "user", "cwd": project + "-2", "message": {"content": project}})
        self.save("notes.txt", "ЛИЧНОЕ")
        self.save(".скрыт.jsonl", header)
        (self.root / "ссылка.jsonl").symlink_to(self.root / "b.jsonl")
        first, second, report = self.run_tool("sessions", ".", "--project", project)
        self.assertEqual([first, second], [{"path": "b.jsonl"}, {"path": "май/a.jsonl"}])
        self.assertEqual(report["summary"], dict(files=3, hits=2, other=1, unknown=0, excluded=2, errors=0))
        empty, = self.run_tool("sessions", ".", "--project", "/work")
        self.assertEqual(empty["summary"]["hits"], 0)

    def test_sessions_unknown_header_is_not_a_negative_match(self):
        self.save("ЛИЧНОЕ.jsonl", "{broken")
        self.save("unknown.jsonl", {"type": "event_msg", "cwd": "/work"})
        self.save("empty.jsonl", "")
        self.save("missing.jsonl", {"type": "session_meta", "payload": {}})
        self.save("long.jsonl", " " * (1024 * 1024) + '{"type":"user","cwd":"/work"}')
        report, = self.run_tool("sessions", ".", "--project", "/work", status=1)
        self.assertEqual(report["summary"]["unknown"], 5)
        self.assertEqual(report["summary"]["hits"], 0)
        self.run_tool("sessions", ".", "--project", " ", status=2)

    def test_owner_excerpt(self):
        lines = [
            {"role": "user", "content": "С-17", "timestamp": "2026-03-01"},
            {"role": "assistant", "content": "ЛИЧНОЕ"},
            {"role": "assistant", "content": "С-17 готова"}
        ]
        self.save("archive.jsonl", "\n".join(json.dumps(m) for m in lines))
        first, last, report = self.run_tool("agent", "archive.jsonl", "--match", "С-17")
        self.assertNotIn("text", first)
        args = ["agent", "archive.jsonl", "--at", str(last["at"]), "--at", str(first["at"]),
                "--expect-sha256", report["sha256"], "--excerpt", "chosen.jsonl"]
        result, = self.run_tool(*args)
        self.assertEqual(result["summary"]["hits"], 2)
        path = self.root / "chosen.jsonl"
        data = path.read_text(encoding="utf-8")
        self.assertEqual([json.loads(s) for s in data.splitlines()], [
            {"at": 1, "role": "user", "text": "С-17"},
            {"at": 3, "role": "assistant", "text": "С-17 готова"},
        ])
        self.assertEqual(self.run_tool(*args, status=1), [{"error": "FileExistsError"}])
        self.assertEqual(path.read_text(encoding="utf-8"), data)
        self.assertEqual(len(self.run_tool("agent", "chosen.jsonl", "--all")), 3)

    def test_excerpt_requires_complete_same_selection(self):
        self.save("notes.txt", "С-17\n")
        hit, report = self.run_tool("text", "notes.txt", "--all")
        args = ["text", "notes.txt", "--at", str(hit["at"]), "--excerpt", "out.jsonl"]
        self.run_tool(*args, status=2)
        args += ["--expect-sha256", report["sha256"]]
        self.run_tool(*args, "--text", status=2)
        self.assertEqual(self.run_tool(*args, "--at", "2", status=1)[0]["error"], "selection-incomplete")
        self.save("notes.txt", "ЛИЧНОЕ\n")
        self.assertEqual(self.run_tool(*args, status=1)[0]["error"], "source-changed")
        self.assertFalse((self.root / "out.jsonl").exists())

    def test_excerpt_from_partial_log(self):
        self.save("partial.jsonl", '{"role":"user","content":"С-17"}\n{ЛИЧНОЕ')
        _, report = self.run_tool("agent", "partial.jsonl", "--all", status=1)
        error, = self.run_tool("agent", "partial.jsonl", "--at", "1", "--excerpt", "out.jsonl",
                               "--expect-sha256", report["sha256"], status=1)
        self.assertEqual(error["error"], "incomplete-scan")
        self.assertFalse((self.root / "out.jsonl").exists())

    def test_owner_telegram_excerpt_omits_service_fields(self):
        self.save("dialog.json", {"messages": [
            {"type": "message", "id": 11, "text": "ЛИЧНОЕ"},
            {"type": "message", "id": 12, "from": "ЛИЧНОЕ", "date": "2026-03-01",
             "text": ["С-17 ", {"text": "адреса нет"}], "reply_to_message_id": 11},
        ]})
        _, report = self.run_tool("telegram", "dialog.json", "--match", "С-17")
        self.run_tool("telegram", "dialog.json", "--at", "2", "--expect-sha256",
                      report["sha256"], "--excerpt", "excerpt.jsonl")
        data = (self.root / "excerpt.jsonl").read_text(encoding="utf-8")
        self.assertEqual(json.loads(data), {"at": 2, "text": "С-17 адреса нет"})

    def test_document_and_board(self):
        self.save("смета.md", "ЛИЧНОЕ\nС-17 Доставка отдельно")
        hit, report = self.run_tool("text", "смета.md", "--match", "с-17")
        self.assertEqual(hit, {"at": 2, "source": "смета.md"})
        self.assertEqual(report["sha256"], hashlib.sha256((self.root / "смета.md").read_bytes()).hexdigest())
        self.save("miro.csv", 'ЛИЧНОЕ\n"С-17,\nуточнить адрес",тег\n')
        hit, report = self.run_tool("csv", "miro.csv", "--at", "2", "--text")
        self.assertIn("С-17,\nуточнить адрес", hit["text"])
        self.assertEqual(report["summary"]["records"], 2)

    def test_return_to_changed_source(self):
        self.save("case.txt", "С-17\n")
        hit, report = self.run_tool("text", "case.txt", "--match", "С-17")
        args = ["text", "case.txt", "--at", str(hit["at"]), "--text", "--expect-sha256", report["sha256"]]
        self.assertEqual(self.run_tool(*args)[0]["text"], "С-17")
        self.save("case.txt", "ЛИЧНОЕ\nС-17\n")
        self.assertEqual(self.run_tool(*args, status=1), [{"source": "case.txt", "error": "source-changed"}])

    def test_agent_messages_and_partial_log(self):
        messages = [
            {"type": "response_item", "payload": {"type": "message", "role": "user",
             "content": [{"type": "input_text", "text": "С-17 к пятнице"}]}},
            {"type": "event_msg", "payload": {"type": "user_message", "message": "ЛИЧНОЕ"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "thinking", "text": "ЛИЧНОЕ"}, {"type": "text", "text": "Добавил доставку"}]}},
            {"role": "system", "content": "ЛИЧНОЕ"},
        ]
        lines = [json.dumps(m) for m in messages]
        lines.insert(1, "{ЛИЧНОЕ")
        self.save("log.jsonl", "\n".join(lines))
        user, reply, report = self.run_tool("agent", "log.jsonl", "--all", "--text", status=1)
        self.assertEqual((user["role"], reply["at"], reply["text"]), ("user", 4, "Добавил доставку"))
        self.assertEqual(report["summary"]["invalid"], 1)
        self.assertEqual(report["summary"]["omitted"], 2)

    def test_chatgpt_chat_and_branch(self):
        def node(parent, text):
            return {"parent": parent, "message": {"author": {"role": "assistant"},
                    "content": {"content_type": "text", "parts": [text]}}}
        chat = {"id": "a", "current_node": "ok", "mapping": {
            "root": {"parent": None, "message": None},
            "other": node("root", "ЛИЧНОЕ"), "ok": node("root", "С-17")}}
        self.save("chats.json", [chat, {"id": "b", "title": "ЛИЧНОЕ"}])
        self.run_tool("chatgpt", "chats.json", "--all", status=1)
        hit, report = self.run_tool("chatgpt", "chats.json", "--chat", "a", "--all", "--text")
        self.assertEqual((hit["text"], hit["id"]), ("С-17", "ok"))
        chat["mapping"]["ok"]["parent"] = "ok"
        self.save("chat.json", chat)
        self.run_tool("chatgpt", "chat.json", "--all", status=1)

    def test_telegram_dates_and_thread(self):
        self.save("dialog.json", {"messages": [
            {"type": "message", "id": 11, "text": "ЛИЧНОЕ", "date": "2026-04-30"},
            {"type": "message", "id": 12, "text": ["С-", {"text": "17"}],
             "date": "2026-05-01T10:00:00", "from": "ЛИЧНОЕ", "reply_to_message_id": 10},
            {"type": "message", "id": 13, "text": "ЛИЧНОЕ", "date": "2026-06-01"},
            {"type": "message", "id": 14, "text": "ЛИЧНОЕ"}]})
        hit, report = self.run_tool("telegram", "dialog.json", "--since", "2026-05-01",
                                    "--before", "2026-06-01", "--all", "--text", status=1)
        self.assertEqual((hit["id"], hit["text"], hit["reply"]), (12, "С-17", 10))
        self.assertEqual(report["summary"]["outside"], 2)
        self.assertEqual(report["summary"]["undated"], 1)

    def test_slack_unavailable_vs_no_matches(self):
        self.save("day.json", [{"type": "message", "text": "С-21", "ts": "1777764000.123456",
                                "thread_ts": "1777764000.000001"}])
        failed, empty = self.run_tool("slack", "absent", "day.json", "--match", "С-17", status=1)
        self.assertIn("error", failed)
        self.assertEqual(empty["summary"]["hits"], 0)
        self.assertNotIn("error", empty)
        hit, report = self.run_tool("slack", "day.json", "--match", "С-17", "--match", "С-21",
                                    "--since", "2026-05-01", "--before", "2026-06-01")
        self.assertEqual(hit["reply"], "1777764000.000001")
        self.save("unknown.json", [{"foo": "ЛИЧНОЕ"}])
        self.run_tool("slack", "unknown.json", "--all", status=1)


if __name__ == "__main__":
    unittest.main()
