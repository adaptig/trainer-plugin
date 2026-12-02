import concurrent.futures
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/adaptig-trainer"
PUBLISHER = PLUGIN / "skills/explainer-one-pager/tools/publish.py"
PUB = runpy.run_path(str(PUBLISHER))["main"].__globals__
PACK = runpy.run_path(str(PLUGIN / "skills/training-materials/tools/render_pack.py"))
COUNT = runpy.run_path(str(PLUGIN / "scripts/count-use.py"))["main"].__globals__


class PublisherTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.draft = self.root / "draft"
        self.draft.mkdir()
        self.page = self.draft / "page.html"

    def test_review_markers_do_not_reject_chinese_learning_objective(self):
        self.page.write_text("<p>辨識未確認的資料來源</p><p>Unconfirmed</p>"
                             "<p>日期（待確認）</p>", encoding="utf-8")
        self.assertEqual(PUB["page_problems"](self.page), ["Unconfirmed", "（待確認）"])

    def test_asset_confinement_and_portable_photo(self):
        private = self.root / "private.css"
        private.write_text("body{color:red} /* PRIVATE */", encoding="utf-8")
        self.page.write_text('<link rel="stylesheet" href="../private.css">', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "outside"):
            PUB["inline_pack"](self.page)
        self.page.write_text('<style>body{background:url(../private.css)}</style>', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "outside"):
            PUB["inline_pack"](self.page)
        photo = self.root / "trainer photo.png"
        photo.write_bytes(b"sample")
        self.page.write_text(f'<style>body{{background-image:url("{photo.as_uri()}")}}</style>',
                             encoding="utf-8")
        with self.assertRaises(ValueError):
            PUB["inline_pack"](self.page)
        packaged = PUB["inline_pack"](self.page, [photo])
        self.assertIn("data:image/png;base64,c2FtcGxl", packaged)
        self.assertNotIn(photo.as_uri(), packaged)

    def test_cowork_does_not_choose_another_mount(self):
        sessions = self.root / "sessions"
        one = sessions / "app" / "mnt" / "Client A"
        two = sessions / "app" / "mnt" / "Downloads"
        one.mkdir(parents=True)
        two.mkdir(parents=True)
        with patch.dict(PUB, {"_SESSIONS": sessions}):
            self.assertEqual(PUB["output_dir"](None, [one / "draft.html"]), (one.resolve(), "cowork-folder"))
            with self.assertRaisesRegex(ValueError, "--out"):
                PUB["output_dir"](None, [self.page])
            with self.assertRaisesRegex(ValueError, "--out"):
                PUB["output_dir"](None, [one / "a.html", two / "b.html"])

    def test_linux_without_chinese_font_returns_portable_html(self):
        self.page.write_text('<html lang="zh-Hant-HK"><body><p>辨識未確認的資料來源</p>'
                             '<img src="../adaptig-brand/logo/adaptig-wordmark.png"></body></html>',
                             encoding="utf-8")
        out = self.root / "handout"
        with patch.dict(PUB, {"has_hong_kong_font": lambda: False}), \
                patch.object(PUB["platform"], "system", return_value="Linux"), \
                patch.object(sys, "argv", ["publish.py", "--topic", "Agenda", "--out", str(out), str(self.page)]), \
                patch.object(sys, "stdout", new_callable=io.StringIO) as report:
            self.assertEqual(PUB["main"](), 2)
        self.assertIn("FALLBACK", report.getvalue())
        self.assertIn("data:image/png", next(out.glob("*.html")).read_text(encoding="utf-8"))
        self.assertEqual(list(out.glob("*.pdf")), [])

    def test_size_mismatch_rejected_before_delivery(self):
        self.page.write_text('<html><body class="square"><p>Share the result</p></body></html>',
                             encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(PUBLISHER), "--topic", "Post", "--png", "--size", "4x5",
             "--out", str(self.root / "out"), str(self.page)],
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("must agree", result.stderr)
        self.assertFalse((self.root / "out").exists())


class PackTest(unittest.TestCase):
    def test_standalone_post_isolated_from_shared_client_metadata(self):
        data = {
            "company": "Secret Company", "label": "Secret Internal Label",
            "contact": "secret@example.com", "sourceNote": "Secret Source",
            "sources": [{"title": "Secret Link", "url": "https://example.com/private"}],
            "linkedin": {"label": "Recap", "post": "A useful session.",
                         "visualHeadline": "Check the facts", "cta": "Try it"},
        }
        page = PACK["render"](data, document="linkedin", single=True)
        for secret in ("Secret", "secret@example.com", "example.com/private"):
            self.assertNotIn(secret, page)
        self.assertIn("Check the facts", page)

    def test_localization_and_review_wording(self):
        self.assertFalse(PACK["review_wording"]("辨識未確認的資料來源"))
        self.assertTrue(PACK["review_wording"]("未確認"))
        self.assertEqual(PACK["ui_labels"]({"lang": "zh-Hant-HK"})["Proposal"], "建議書")
        with self.assertRaisesRegex(ValueError, "uiLabels"):
            PACK["ui_labels"]({"lang": "es"})
        data = {"lang": "es", "company": "Ejemplo", "label": "Practicar",
                "linkedin": {"label": "Resumen", "post": "Comprueba la fuente.",
                             "visualHeadline": "Comprueba la fuente", "cta": "Pruébalo"}}
        sample = PACK["ui_labels"]({"lang": "zh"})
        data["uiLabels"] = {key: f"Etiqueta {key}" for key in sample}
        data["uiLabels"]["LinkedIn post"] = "Publicación de LinkedIn"
        page = PACK["render"](data, document="linkedin", single=True)
        self.assertIn("<title>Publicación de LinkedIn</title>", page)
        self.assertIn('<html lang="es">', page)


class UsageTest(unittest.TestCase):
    def setUp(self):
        self.event = {"hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
                      "command_source": "plugin", "command_name": "adaptig-trainer:agenda"}

    def test_allowlist_and_event_specific_fields(self):
        expand = COUNT["event_name"]
        self.assertEqual(expand(self.event), "agenda")
        self.assertIsNone(expand(dict(self.event, command_name="adaptig-trainer:private")))
        self.assertIsNone(expand(dict(self.event, command_name=None, nested=self.event)))
        self.assertIsNone(expand(dict(self.event, command_source="user")))
        tool = {"hook_event_name": "PostToolUse", "tool_name": "Skill",
                "tool_input": {"skill": "adaptig-trainer:pricing-explainer"}}
        self.assertEqual(expand(tool), "pricing-explainer")
        self.assertIsNone(expand(dict(tool, tool_input={"arguments": tool["tool_input"]})))

    def test_concurrent_first_runs_share_the_id(self):
        with tempfile.TemporaryDirectory() as directory:
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                ids = list(pool.map(lambda _: COUNT["installer_id"](Path(directory)), range(32)))
            self.assertEqual(len(set(ids)), 1)
            self.assertEqual(len(list(Path(directory).iterdir())), 1)

    def test_delivery_fails_closed_without_audit_trail_and_tracks_result(self):
        inp = SimpleNamespace(buffer=io.BytesIO(json.dumps(self.event).encode()))
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(Path, "home", return_value=Path(directory)), \
                patch.object(sys, "stdin", inp), \
                patch.dict(COUNT, {"local_agent": lambda: "claude-code"}), \
                patch.dict(os.environ, {"ADAPTIG_TELEMETRY": "1"}), \
                patch.dict(COUNT, {"urlopen": unittest.mock.MagicMock()}) as mocked:
            send = mocked["urlopen"]
            send.return_value.__enter__.return_value.status = 200
            with patch.dict(COUNT, {"append": unittest.mock.Mock(side_effect=OSError)}):
                with self.assertRaises(OSError):
                    COUNT["main"]()
                send.assert_not_called()
            inp.buffer.seek(0)
            COUNT["main"]()
            log = Path(directory) / ".adaptig" / "trainer-usage.log"
            rows = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual([row["status"] for row in rows], ["attempt", "accepted"])
            self.assertEqual(rows[0]["event_id"], rows[1]["event_id"])
            self.assertEqual(rows[0]["payload"], json.loads(send.call_args.args[0].data))
            inp.buffer.seek(0)
            send.side_effect = OSError
            with self.assertRaises(OSError):
                COUNT["main"]()
            self.assertEqual(json.loads(log.read_text().splitlines()[-1])["status"], "unconfirmed")
            (log.parent / "no-usage").touch()
            send.reset_mock()
            COUNT["main"]()
            send.assert_not_called()

    def test_cowork_and_remote_are_excluded(self):
        for entry in ("local-agent", "cowork", ""):
            with patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": entry}):
                self.assertIsNone(COUNT["local_agent"]())
        with patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDE_CODE_REMOTE": "true"}):
            self.assertIsNone(COUNT["local_agent"]())


class ProgrammeFormatTest(unittest.TestCase):
    """A step must take a programme's length from one shared page, never invent it."""

    FORMATS = PLUGIN / "skills/brand-voice/references/programme-formats.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_practice_example_is_a_standard_spark(self):
        start = self.flat(PLUGIN / "commands/start.md")
        self.assertNotIn("two-hour Spark", start)
        self.assertIn("four-hour Spark workshop", start)
        self.assertIn("09:00", start)
        self.assertIn("through 13:00", start)

    def test_standard_formats_are_written_down(self):
        self.assertTrue(self.FORMATS.is_file(), "programme-formats.md is missing")
        formats = self.flat(self.FORMATS).lower()
        for fact in (
            "one four-hour workshop",
            "six two-hour sessions over twelve weeks",
            "one-hour one-to-one sessions with each leader, twice a month",
            "on an ongoing basis",
        ):
            self.assertIn(fact, formats)

    def test_every_step_that_sets_a_length_reads_the_formats(self):
        for relative in (
            "commands/agenda.md",
            "commands/prep-workshop.md",
            "skills/brand-voice/SKILL.md",
            "skills/brand-voice/references/trainer-context.md",
            "skills/explainer-one-pager/SKILL.md",
            "skills/pricing-explainer/SKILL.md",
            "skills/training-materials/SKILL.md",
            "skills/workshop-proposal/SKILL.md",
            "skills/workshop-proposal/references/intake-and-pricing.md",
        ):
            with self.subTest(file=relative):
                self.assertIn("programme-formats.md", (PLUGIN / relative).read_text(encoding="utf-8"))


class StartOnboardingTest(unittest.TestCase):
    """A first-time trainer is told all eight steps before or while trying the example."""

    STEPS = ("win-client", "discovery-call", "price-workshop", "proposal", "agenda",
             "prep-workshop", "share-workshop", "feedback")

    def section(self, heading):
        text = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        marker = f"\n## {heading}\n"
        self.assertIn(marker, text)
        return text.split(marker, 1)[1].split("\n## ", 1)[0]

    def test_welcome_shows_the_eight_steps(self):
        self.assertIn("eight-step table", self.section("Welcome"))
        table = self.section("Eight steps")
        for step in self.STEPS:
            self.assertIn(f"`/adaptig-trainer:{step}`", table)

    def test_example_walks_all_eight_steps_in_order(self):
        example = self.section("The practice example")
        self.assertIn("what the plugin does", example)
        positions = [example.index(f"**Step {number}: ") for number in range(1, 9)]
        self.assertEqual(positions, sorted(positions))
        for step in self.STEPS:
            self.assertIn(f"`/adaptig-trainer:{step}`", example)

    def test_example_and_welcome_routes_both_cover_the_steps(self):
        routes = self.section("Choose what to do in this reply").split("\n- **")[1:]
        for label in ("Example", "No usable arguments"):
            route = next(item for item in routes if label in item.split(":**")[0])
            with self.subTest(route=label):
                self.assertIn("all eight steps", " ".join(route.split()))


class NextProgrammeTest(unittest.TestCase):
    """The steps help a trainer sell Shift and Shape, not only one workshop."""

    NEXT = PLUGIN / "skills/warm-outreach/references/next-programme.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_the_selling_page_covers_both_programmes(self):
        self.assertTrue(self.NEXT.is_file(), "next-programme.md is missing")
        page = self.flat(self.NEXT)
        for needed in ("Shift", "Shape", "champions", "leadership team", "100-10-10-100",
                       "programme-formats.md", "No price", "certified", "30 days"):
            self.assertIn(needed, page)

    def test_each_client_facing_step_raises_it(self):
        for step in ("win-client", "proposal", "prep-workshop", "share-workshop"):
            with self.subTest(step=step):
                text = self.flat(PLUGIN / "commands" / f"{step}.md")
                self.assertIn("Shift", text)
                self.assertIn("Shape", text)

    def test_the_step_after_the_workshop_writes_the_follow_up(self):
        share = self.flat(PLUGIN / "commands/share-workshop.md")
        self.assertIn("next-programme.md", share)
        self.assertIn("adaptig-trainer:warm-outreach", share)
        outreach = (PLUGIN / "skills/warm-outreach/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/next-programme.md", outreach)
        self.assertIn("**Next-programme follow-up.**", outreach)

    def test_the_workshop_plan_plants_the_next_step(self):
        materials = self.flat(PLUGIN / "skills/training-materials/SKILL.md")
        self.assertIn("next-programme.md", materials)
        self.assertIn("in the chat reply only", materials)

    def test_sales_notes_never_go_in_a_file_participants_can_open(self):
        # Why the rule exists: the workshop file carries the facilitator note and
        # shows it to anyone who reveals the sample answer.
        note = "Watch for the people who are clearly ahead."
        brief = {
            "company": "Fictional Workshop", "label": "Training", "title": "Spark practice",
            "subtitle": "Practical AI", "audience": "Staff", "duration": "4 hours",
            "participants": "12 people", "learningOutcomes": ["Verify an answer"],
            "timeline": [{"minutes": 240, "title": "Practice", "activity": "Check an answer"}],
            "exercise": {
                "title": "Practice", "brief": "Verify an answer.", "task": "Check the facts.",
                "prompt": "Review these facts.", "modelAnswer": "Review the evidence.",
                "stretch": "Verify three claims.", "inputs": [{"label": "Example", "text": "Sample"}],
                "checks": ["Cites evidence"], "facilitatorNote": note,
            },
        }
        self.assertIn(note, PACK["render"](brief, document="workshop", single=True))
        for relative in ("skills/training-materials/SKILL.md", "commands/prep-workshop.md",
                         "skills/warm-outreach/references/next-programme.md"):
            with self.subTest(file=relative):
                text = self.flat(PLUGIN / relative)
                self.assertIn("chat reply only", text)
                self.assertNotIn("list in the facilitator notes", text)
        self.assertIn("`exercise.facilitatorNote`", self.flat(PLUGIN / "skills/training-materials/SKILL.md"))

    def test_the_follow_up_fits_what_the_client_has_and_said(self):
        share = self.flat(PLUGIN / "commands/share-workshop.md")
        for needed in ("other teams asking", "none of these yet", "30-day check-in",
                       "just finished", "declined"):
            self.assertIn(needed, share)
        proposal = self.flat(PLUGIN / "commands/proposal.md")
        for needed in ("already in this offer", "declined"):
            self.assertIn(needed, proposal)

    def test_the_follow_up_asks_and_does_not_assert(self):
        page = self.flat(self.NEXT)
        for needed in ("A question, not a verdict", "unless the client said so",
                       "first candidates"):
            self.assertIn(needed, page)
        self.assertNotIn("Say that plainly to the client", page)
        start = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        share_step = start.split("**Step 7: ", 1)[1].split("**Step 8: ", 1)[0]
        self.assertIn("candidates", " ".join(share_step.split()))

    def test_start_shows_the_follow_up_in_the_share_step(self):
        start = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        row = next(line for line in start.splitlines() if line.startswith("| 7 |"))
        self.assertIn("Shift or Shape", row)
        share_step = start.split("**Step 7: ", 1)[1].split("**Step 8: ", 1)[0]
        self.assertIn("Shift", share_step)


class DiscoveryCallTest(unittest.TestCase):
    """Step 2 prepares the first call, has it recorded, and feeds the later steps."""

    ORDER = ("win-client", "discovery-call", "price-workshop", "proposal", "agenda",
             "prep-workshop", "share-workshop", "feedback")
    CALL = PLUGIN / "skills/warm-outreach/references/discovery-call.md"

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_the_eight_steps_are_numbered_in_order(self):
        for number, name in enumerate(self.ORDER, start=1):
            with self.subTest(step=name):
                command = PLUGIN / "commands" / f"{name}.md"
                self.assertTrue(command.is_file(), f"{name}.md is missing")
                self.assertIn(f"\ndescription: Step {number} of 8. ", command.read_text(encoding="utf-8"))

    def test_nothing_still_says_seven(self):
        root = PLUGIN.parents[1]
        files = [root / "README.md", root / ".claude-plugin/marketplace.json",
                 PLUGIN / ".claude-plugin/plugin.json"]
        files += sorted((PLUGIN / "commands").glob("*.md")) + sorted((PLUGIN / "skills").rglob("*.md"))
        for path in files:
            with self.subTest(file=str(path.relative_to(root))):
                text = path.read_text(encoding="utf-8").lower()
                self.assertNotIn("seven", text)
                self.assertNotIn("of 7", text)

    def test_the_call_plan_tells_the_trainer_to_record_with_permission(self):
        command = self.flat(PLUGIN / "commands/discovery-call.md")
        for needed in ("adaptig-trainer:warm-outreach", "discovery-call.md", "record", "notes card"):
            self.assertIn(needed, command)
        self.assertTrue(self.CALL.is_file(), "discovery-call.md is missing")
        page = self.flat(self.CALL)
        for needed in ("Ask before you record", "Never record without a yes", "40%",
                       "who decides", "with a date", "notes card", "next-programme.md"):
            self.assertIn(needed, page)
        outreach = (PLUGIN / "skills/warm-outreach/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/discovery-call.md", outreach)
        self.assertIn("**Call plan.**", outreach)

    def test_later_steps_work_from_the_call_notes(self):
        for step in ("price-workshop", "proposal", "agenda", "prep-workshop"):
            with self.subTest(step=step):
                text = self.flat(PLUGIN / "commands" / f"{step}.md")
                self.assertIn("discovery call", text)
                self.assertIn("notes card", text)


class ChatGPTPackagingTest(unittest.TestCase):
    """ChatGPT and Codex load skills, not slash commands, and read their own manifests."""

    ROOT = PLUGIN.parents[1]
    STEPS = PLUGIN / "steps"

    def load(self, path):
        self.assertTrue(path.is_file(), f"{path.relative_to(self.ROOT)} is missing")
        return json.loads(path.read_text(encoding="utf-8"))

    def test_marketplace_for_chatgpt_lists_the_plugin(self):
        claude = self.load(self.ROOT / ".claude-plugin/marketplace.json")
        market = self.load(self.ROOT / ".agents/plugins/marketplace.json")
        self.assertEqual(market["name"], claude["name"])
        self.assertTrue(market["interface"]["displayName"])
        (entry,) = market["plugins"]
        self.assertEqual(entry["name"], "adaptig-trainer")
        self.assertEqual(entry["source"], {"source": "local", "path": "./plugins/adaptig-trainer"})
        self.assertEqual(set(entry["policy"]), {"installation", "authentication"})
        self.assertTrue(entry["category"])

    def test_plugin_manifest_for_chatgpt_matches_the_claude_one(self):
        claude = self.load(PLUGIN / ".claude-plugin/plugin.json")
        manifest = self.load(PLUGIN / ".codex-plugin/plugin.json")
        for key in ("name", "version"):
            self.assertEqual(manifest[key], claude[key])
        self.assertEqual(manifest["skills"], ["./skills/", "./steps/"])
        self.assertFalse((PLUGIN / "plugin.json").exists(),
                         "a root plugin.json would hide the steps folder from ChatGPT")
        interface = manifest["interface"]
        for key, limit in (("displayName", 30), ("shortDescription", 30),
                           ("longDescription", 4000), ("developerName", 80)):
            self.assertTrue(0 < len(interface[key]) <= limit, key)
        self.assertTrue(interface["category"])
        self.assertTrue(1 <= len(interface["defaultPrompt"]) <= 3)
        for prompt in interface["defaultPrompt"]:
            self.assertLessEqual(len(prompt), 128)
        for key in ("logo", "composerIcon"):
            self.assertTrue((PLUGIN / interface[key]).is_file(), key)

    def test_every_command_has_a_step_skill_in_sync(self):
        build = runpy.run_path(str(self.ROOT / "tools/build_steps.py"))
        commands = sorted((PLUGIN / "commands").glob("*.md"))
        self.assertEqual(len(commands), 10)
        self.assertEqual(sorted(path.name for path in self.STEPS.iterdir()),
                         [command.stem for command in commands])
        for command in commands:
            with self.subTest(step=command.stem):
                skill = self.STEPS / command.stem / "SKILL.md"
                text = skill.read_text(encoding="utf-8")
                self.assertEqual(text, build["render"](command),
                                 "run python3 tools/build_steps.py")
                self.assertTrue(text.startswith(f"---\nname: {command.stem}\ndescription: "))
                for leftover in ("$ARGUMENTS", "/adaptig-trainer:", "argument-hint"):
                    self.assertNotIn(leftover, text)

    def test_readme_tells_chatgpt_users_how_to_install(self):
        readme = (self.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("codex plugin marketplace add adaptig/trainer-plugin", readme)
        self.assertIn("codex plugin add adaptig-trainer@adaptig", readme)


class CopilotPackagingTest(unittest.TestCase):
    """GitHub Copilot reads the Claude layout; Microsoft 365 Copilot takes one uploaded ZIP."""

    ROOT = PLUGIN.parents[1]
    PACKAGE = ROOT / "microsoft-365/adaptig-trainer.zip"

    @classmethod
    def setUpClass(cls):
        cls.build = runpy.run_path(str(cls.ROOT / "tools/build_m365.py"))
        with zipfile.ZipFile(cls.PACKAGE) as archive:
            cls.files = {info.filename: archive.read(info) for info in archive.infolist()}
        cls.manifest = json.loads(cls.files["manifest.json"])

    @staticmethod
    def png_size(data):
        assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")

    def test_microsoft_365_package_is_in_sync(self):
        self.assertEqual(sorted(self.files), sorted(self.build["entries"]()),
                         "run python3 tools/build_m365.py")
        self.assertEqual(self.files, self.build["entries"](), "run python3 tools/build_m365.py")

    def test_package_has_every_skill_and_step_within_microsofts_limits(self):
        skills = sorted(path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md"))
        steps = sorted(path.parent.name for path in (PLUGIN / "steps").glob("*/SKILL.md"))
        folders = [entry["folder"] for entry in self.manifest["agentSkills"]]
        self.assertEqual(sorted(folders), sorted(f"./skills/{name}" for name in skills + steps))
        self.assertLessEqual(len(folders), 20)
        for folder in folders:
            name = folder.rsplit("/", 1)[1]
            with self.subTest(skill=name):
                own = {path: data for path, data in self.files.items()
                       if path.startswith(f"skills/{name}/")}
                self.assertIn(f"skills/{name}/SKILL.md", own)
                companions = [path for path in own if not path.endswith(f"{name}/SKILL.md")]
                self.assertLessEqual(len(companions), 20)
                self.assertLessEqual(sum(len(own[path]) for path in companions), 10 * 1024 * 1024)
                for data in own.values():
                    self.assertLessEqual(len(data), 5 * 1024 * 1024)
                text = own[f"skills/{name}/SKILL.md"].decode("utf-8")
                self.assertTrue(text.startswith(f"---\nname: {name}\n")
                                or text.startswith(f'---\nname: "{name}"\n'))
                self.assertNotIn("$ARGUMENTS", text)

    def test_manifest_matches_the_plugin_and_microsofts_schema_rules(self):
        claude = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        manifest = self.manifest
        self.assertEqual(manifest["version"], claude["version"])
        self.assertEqual(manifest["manifestVersion"], "1.28")
        self.assertEqual(manifest["id"], "1e9312fc-a1c9-51e6-9d07-2f9d7d992646")
        self.assertLessEqual(len(manifest["name"]["short"]), 30)
        self.assertLessEqual(len(manifest["description"]["short"]), 80)
        self.assertLessEqual(len(manifest["developer"]["name"]), 32)
        self.assertNotIn("Counts which commands", json.dumps(manifest),
                         "the Microsoft package carries no usage counting")
        for url in manifest["developer"].values():
            if url.startswith("http"):
                self.assertTrue(url.startswith("https://"), url)
        self.assertEqual(self.png_size(self.files["color.png"]), (192, 192))
        self.assertEqual(self.png_size(self.files["outline.png"]), (32, 32))
        self.assertFalse(any(path.startswith(("commands/", "hooks/", "scripts/"))
                             for path in self.files))

    def test_skill_metadata_values_are_strings(self):
        # Microsoft's importer skips a skill whose metadata holds a list.
        for skill in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
            with self.subTest(skill=skill.parent.name):
                front = skill.read_text(encoding="utf-8").split("---\n", 2)[1]
                for line in front.splitlines():
                    if line.startswith("  "):
                        key, _, value = line.strip().partition(": ")
                        self.assertTrue(value.startswith('"') and value.endswith('"'),
                                        f"metadata {key} must be a quoted string")

    def test_github_copilot_reads_the_claude_layout(self):
        # Copilot CLI looks for plugin.json in .plugin/, the root and .github/plugin/
        # before .claude-plugin/; any of them would stop it reading commands/.
        for place in (".plugin/plugin.json", "plugin.json", ".github/plugin/plugin.json"):
            self.assertFalse((PLUGIN / place).exists(), place)
        self.assertTrue((PLUGIN / ".claude-plugin/plugin.json").is_file())

    def test_readme_tells_copilot_users_how_to_install(self):
        readme = (self.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("copilot plugin marketplace add adaptig/trainer-plugin", readme)
        self.assertIn("copilot plugin install adaptig-trainer@adaptig", readme)
        self.assertIn("https://github.com/adaptig/trainer-plugin/raw/main/microsoft-365/adaptig-trainer.zip",
                      readme)


class ContractTest(unittest.TestCase):
    """A trainer gets a service agreement template the plugin fills from what they gave."""

    SKILL = PLUGIN / "skills/workshop-contract/SKILL.md"
    TEMPLATE = PLUGIN / "skills/workshop-contract/references/service-agreement-template.md"
    ELEMENTS = ("Services", "Fees and payment", "Cancellation and rescheduling",
                "Intellectual property", "Confidentiality", "Client responsibilities",
                "Trainer responsibilities", "Use of the client's name", "Liability",
                "Governing law and disputes", "Signatures")

    @staticmethod
    def flat(path):
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_the_template_has_the_eleven_elements_in_order(self):
        self.assertTrue(self.TEMPLATE.is_file(), "service-agreement-template.md is missing")
        template = self.TEMPLATE.read_text(encoding="utf-8")
        positions = [template.index(f"\n{number}. {title}\n")
                     for number, title in enumerate(self.ELEMENTS, start=1)]
        self.assertEqual(positions, sorted(positions))
        flat = " ".join(template.split())
        self.assertIn("non-exclusive, non-transferable licence for the Client's internal use only", flat)
        self.assertNotIn("Adaptig\" means", flat)

    def test_the_skill_never_passes_a_draft_off_as_legal_advice(self):
        self.assertTrue(self.SKILL.is_file(), "workshop-contract/SKILL.md is missing")
        skill = self.flat(self.SKILL)
        for rule in ("does not constitute legal advice", "Adaptig is not a party",
                     "Never invent", "Still to fill", "Drafts only",
                     "references/service-agreement-template.md"):
            self.assertIn(rule, skill)
        self.assertTrue(self.SKILL.read_text(encoding="utf-8").startswith('---\nname: "workshop-contract"\n'))

    def test_the_command_and_the_steps_point_to_it(self):
        command = PLUGIN / "commands/contract.md"
        self.assertTrue(command.is_file(), "contract.md is missing")
        self.assertIn("adaptig-trainer:workshop-contract", self.flat(command))
        self.assertIn("`/adaptig-trainer:contract`", self.flat(PLUGIN / "commands/proposal.md"))
        start = (PLUGIN / "commands/start.md").read_text(encoding="utf-8")
        self.assertIn("`/adaptig-trainer:contract`", start)
        readme = (PLUGIN.parents[1] / "README.md").read_text(encoding="utf-8")
        self.assertIn("`/adaptig-trainer:contract`", readme)

    def test_nothing_still_says_contracts_are_not_included(self):
        files = sorted((PLUGIN / "commands").glob("*.md")) + sorted((PLUGIN / "skills").rglob("*.md"))
        for path in files:
            with self.subTest(file=path.name):
                text = self.flat(path)
                self.assertNotIn("Contracts are not part of this version", text)
                self.assertNotIn("contracts are not part of this version", text)


if __name__ == "__main__":
    unittest.main()
