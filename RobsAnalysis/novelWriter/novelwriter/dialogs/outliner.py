from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
    QDoubleSpinBox
)

from novelwriter import CONFIG, SHARED
from novelwriter.ai.llm_client import LLMClient
from novelwriter.enum import nwItemClass, nwItemType
import json


class GuiOutliner(QDialog):
    """Popup to generate a high-level novel outline as JSON and create
    two notes under an 'Outline' root: 'Main' (idea) and 'Outline' (JSON).
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Creator"))
        self.setModal(True)

        # Inputs
        self._idea = QTextEdit(self)
        self._idea.setPlaceholderText(self.tr("Describe the core concept / premise for your novel..."))
        self._chapters = QSpinBox(self); self._chapters.setRange(4, 100); self._chapters.setValue(24)

        # Settings (match AI Assistant set, without style)
        self._s_base = QLineEdit(CONFIG.ai_base_url)
        self._s_key = QLineEdit(CONFIG.ai_api_key); self._s_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._s_model = QLineEdit(CONFIG.ai_model)
        self._s_temp = QDoubleSpinBox(); self._s_temp.setRange(0.0, 2.0); self._s_temp.setSingleStep(0.05); self._s_temp.setValue(CONFIG.ai_temperature)
        self._s_top_p = QDoubleSpinBox(); self._s_top_p.setRange(0.0, 1.0); self._s_top_p.setSingleStep(0.05); self._s_top_p.setValue(CONFIG.ai_top_p)
        self._s_max = QSpinBox(); self._s_max.setRange(0, 409600); self._s_max.setValue(CONFIG.ai_max_tokens)
        self._s_ctx = QSpinBox(); self._s_ctx.setRange(0, 1048576); self._s_ctx.setValue(CONFIG.ai_context_window)
        self._s_timeout = QDoubleSpinBox(); self._s_timeout.setRange(1.0, 600.0); self._s_timeout.setSingleStep(1.0); self._s_timeout.setValue(CONFIG.ai_timeout)

        sform = QFormLayout()
        sform.addRow(self.tr("Base URL"), self._s_base)
        sform.addRow(self.tr("API Key"), self._s_key)
        sform.addRow(self.tr("Model"), self._s_model)
        sform.addRow(self.tr("Temperature"), self._s_temp)
        sform.addRow(self.tr("Top P"), self._s_top_p)
        sform.addRow(self.tr("Max Tokens"), self._s_max)
        sform.addRow(self.tr("Context"), self._s_ctx)
        sform.addRow(self.tr("Timeout (s)"), self._s_timeout)
        self._settingsBox = QGroupBox(self.tr("Settings")); self._settingsBox.setLayout(sform)

        # Output
        self._output = QTextEdit(self); self._output.setPlaceholderText(self.tr("Generated outline JSON will appear here"))

        # Buttons
        self._btnGen = QPushButton(self.tr("Generate Outline"))
        self._btnCreate = QPushButton(self.tr("Create Notes"))
        self._btnCreateCh = QPushButton(self.tr("Create Chapter Notes"))
        self._btnWrite = QPushButton(self.tr("Write Chapters"))
        self._btnRunAll = QPushButton(self.tr("Prompt to Novel"))
        self._btnClose = QPushButton(self.tr("Close"))
        self._btnGen.clicked.connect(self._on_generate)
        self._btnCreate.clicked.connect(self._on_create)
        self._btnCreateCh.clicked.connect(self._on_create_chapter_notes)
        self._btnWrite.clicked.connect(self._on_write_chapters)
        self._btnRunAll.clicked.connect(self._on_full_pipeline)
        self._btnClose.clicked.connect(self.reject)

        # Layout
        grid = QGridLayout()
        grid.addWidget(QLabel(self.tr("Idea / Premise")), 0, 0)
        grid.addWidget(self._idea, 1, 0)
        grid.addWidget(QLabel(self.tr("Chapters")), 0, 1)
        grid.addWidget(self._chapters, 1, 1)
        grid.addWidget(QLabel(self.tr("Outline (JSON)")), 2, 0, 1, 2)
        grid.addWidget(self._output, 3, 0, 1, 2)

        btns = QHBoxLayout(); btns.addWidget(self._btnGen); btns.addWidget(self._btnCreate); btns.addWidget(self._btnCreateCh); btns.addWidget(self._btnWrite); btns.addWidget(self._btnRunAll); btns.addStretch(1); btns.addWidget(self._btnClose)

        left = QVBoxLayout(); left.addLayout(grid); left.addLayout(btns)
        right = QVBoxLayout(); right.addWidget(self._settingsBox)
        rightPane = QWidget(); rightPane.setLayout(right)
        split = QHBoxLayout(); split.addLayout(left, 3); split.addWidget(rightPane, 1)
        self.setLayout(split)
        self.resize(1150, 760)

    # UI pump and tree refresh helper
    def _pump(self, refresh_handles: list[str] | None = None) -> None:
        try:
            if refresh_handles:
                SHARED.project.tree.refreshItems(refresh_handles)
        except Exception:
            pass
        try:
            from PyQt6.QtWidgets import QApplication
            QApplication.processEvents()
        except Exception:
            pass

    def _apply_settings(self) -> None:
        CONFIG.ai_base_url = self._s_base.text().strip() or CONFIG.ai_base_url
        CONFIG.ai_api_key = self._s_key.text().strip()
        CONFIG.ai_model = self._s_model.text().strip() or CONFIG.ai_model
        CONFIG.ai_temperature = float(self._s_temp.value())
        CONFIG.ai_top_p = float(self._s_top_p.value())
        CONFIG.ai_max_tokens = int(self._s_max.value())
        CONFIG.ai_context_window = int(self._s_ctx.value())
        CONFIG.ai_timeout = float(self._s_timeout.value())
        CONFIG.saveConfig()

    def _on_generate(self) -> None:
        self._pump()
        self._apply_settings()
        idea = self._idea.toPlainText().strip()
        n = int(self._chapters.value())
        if not idea:
            self._output.setPlainText(self.tr("Please enter an idea/premise first."))
            return
        client = LLMClient(CONFIG.ai_base_url, CONFIG.ai_api_key or None, CONFIG.ai_timeout)
        template = self._beats_24()
        system = (
            "You are an experienced story outliner. Output STRICT JSON only."
            " Do not include comments, headings, backticks, or markdown of any kind."
            " Do not prefix with titles like 'Outline' or '## Outline'."
            " Return a single JSON array only."
        )
        user = (
            "Create a high-level chapter outline as a JSON array of objects with keys:"
            " number (int, 1..N), title (string), summary (1â€“2 sentences), beats (array of up to 4 concise bullet strings)."
            f" Use the following 24-beat template as canonical structure, but map proportionally to N={n} chapters by MERGING adjacent beats when N<24, or SPLITTING evenly when N>24."
            " Preserve the progression (hookâ†’sparkâ†’incitingâ†’...â†’aftermath)."
            " Extract protagonist, flaw, antagonist/force, goal, and theme from the premise where possible."
            " IMPORTANT: Output a single JSON array ONLY. No preface, no headings, no code fences."
            f"\nPremise:\n{idea}\n\n24-Beat Template:\n{template}\n"
        )
        text = client.chat(
            model=CONFIG.ai_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=max(0.2, CONFIG.ai_temperature - 0.2),
            top_p=CONFIG.ai_top_p,
            max_tokens=(CONFIG.ai_max_tokens or 16384),
        )
        text = LLMClient.clean_text(text)
        cleaned = self._sanitize_json_array(text)
        self._output.setPlainText(cleaned if cleaned else text.strip())
        self._pump()

    def _on_create(self) -> None:
        self._pump()
        idea = self._idea.toPlainText().strip()
        js = self._output.toPlainText().strip()
        if not SHARED.hasProject:
            return
        root = self._ensure_outline_root()
        if not root:
            return
        # Create Main note
        main = SHARED.project.newFile(self.tr("Main"), root)
        if main:
            SHARED.project.writeNewFile(main, 2, False, idea)
        # Create Outline note
        out = SHARED.project.newFile(self.tr("Outline"), root)
        if out:
            SHARED.project.writeNewFile(out, 2, False, js)
        self._pump([root])
        # Derive and save Writing Style note under 'Novel style'
        try:
            self._derive_and_save_writing_style(idea, js)
        except Exception:
            pass
        self._pump()

    def _on_create_chapter_notes(self) -> None:
        self._pump()
        if not SHARED.hasProject:
            self._output.setPlainText(self.tr("No open project."))
            return
        data = self._sanitize_json_array(self._output.toPlainText()) or self._output.toPlainText().strip()
        try:
            outline = json.loads(data)
            if not isinstance(outline, list):
                raise ValueError("Outline JSON must be a list")
        except Exception as exc:
            self._output.setPlainText(self.tr(f"Invalid Outline JSON: {exc}"))
            return

        # Ensure all target roots exist
        h_outline = self._ensure_outline_root()
        h_chars = self._ensure_root_named("Characters", nwItemClass.CHARACTER)
        h_rels = self._ensure_root_named("Relationships", nwItemClass.CUSTOM)
        h_env = self._ensure_root_named("Environment/Scenery", nwItemClass.CUSTOM)
        h_arc = self._ensure_root_named("Story Arc", nwItemClass.CUSTOM)
        h_objs = self._ensure_root_named("Objects", nwItemClass.OBJECT)

        client = LLMClient(CONFIG.ai_base_url, CONFIG.ai_api_key or None, CONFIG.ai_timeout)
        prev_summary = ""
        prev_last2 = []
        for ch in sorted(outline, key=lambda x: int(x.get("number", 0))):
            try:
                num = int(ch.get("number"))
            except Exception:
                continue
            title = ch.get("title") or f"Chapter {num}"
            beats = ch.get("beats") or []
            summary = ch.get("summary") or ""
            user = (
                "Expand the given chapter outline into detailed, parseable JSON.\n"
                "Schema: {\n"
                "  'chapter': int, 'title': str,\n"
                "  'chapter_goal': str, 'chapter_stakes': str,\n"
                "  'step_plan': [str,...],\n"
                "  'summary': str,\n"
                "  'last_two_paragraphs': [str, str],\n"
                "  'relationships': [str,...],\n"
                "  'environment': [str,...],\n"
                "  'story_arc': [str,...],\n"
                "  'characters': [{'name':str,'state':str,'goal':str}],\n"
                "  'objects': [{'name':str,'state':str,'purpose':str}]\n"
                "}\n"
                "Requirements: step_plan must contain 12-20 ordered steps that form a causal chain (action -> obstacle -> reaction/decision -> new state).\n"
                "Each step should move the story forward and avoid restating prior reveals.\n"
                "Write STRICT JSON only. Keep continuity with prior context if provided.\n"
                f"Chapter: {num} - {title}\n"
                f"Beats: {json.dumps(beats, ensure_ascii=False)}\n"
                f"Outline summary: {summary}\n"
                f"Previous summary: {prev_summary or '(none)'}\n"
                f"Previous last two paragraphs: {json.dumps(prev_last2, ensure_ascii=False) if prev_last2 else '[]'}\n"
            )
            system = (
                "You are a meticulous story planner. Output JSON only, no commentary."
            )
            text = client.chat(
                model=CONFIG.ai_model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=max(0.3, CONFIG.ai_temperature - 0.2),
                top_p=CONFIG.ai_top_p,
                max_tokens=min(8192, max(2048, CONFIG.ai_max_tokens or 8192)),
            )
            text = LLMClient.clean_text(text)
            try:
                detail = json.loads(text)
            except Exception:
                # Store raw text to allow manual correction
                detail = {
                    "chapter": num,
                    "title": title,
                    "raw": text.strip(),
                }

            # Create Chapter note under Outline
            ch_title = f"Chapter {num}: {title}"
            ch_note = SHARED.project.newFile(ch_title, h_outline)
            if ch_note:
                SHARED.project.writeNewFile(ch_note, 2, False, json.dumps(detail, ensure_ascii=False, indent=2))

            # Distribute to other sections if available in parsed form
            rels = detail.get("relationships", []) if isinstance(detail, dict) else []
            envs = detail.get("environment", []) if isinstance(detail, dict) else []
            arc = detail.get("story_arc", []) if isinstance(detail, dict) else []
            chars = detail.get("characters", []) if isinstance(detail, dict) else []
            objs = detail.get("objects", []) if isinstance(detail, dict) else []

            def _mk(parent, label, payload):
                if not parent:
                    return
                h = SHARED.project.newFile(label, parent)
                if h:
                    SHARED.project.writeNewFile(h, 2, False, json.dumps(payload, ensure_ascii=False, indent=2))

            _mk(h_rels, f"Ch{num:02d} Relationships", rels)
            _mk(h_env, f"Ch{num:02d} Environment", envs)
            _mk(h_arc, f"Ch{num:02d} Story Arc", arc)
            _mk(h_chars, f"Ch{num:02d} Characters", chars)
            _mk(h_objs, f"Ch{num:02d} Objects", objs)

            # Update continuity context for next chapter
            prev_summary = detail.get("summary", prev_summary) if isinstance(detail, dict) else prev_summary
            prev_last2 = detail.get("last_two_paragraphs", prev_last2) if isinstance(detail, dict) else prev_last2

        self._pump([h_outline])

    # Scene planning using LLM
    def _plan_chapter_scenes(self, num: int, title: str, steps, summary, chars, rels, env, arc, objs) -> list[dict]:
        try:
            client = LLMClient(CONFIG.ai_base_url, CONFIG.ai_api_key or None, CONFIG.ai_timeout)
            system = (
                "You plan chapter scenes for a novel. Output STRICT JSON: a list of scenes where each item has "
                "{index, purpose, goal, obstacle, turning_point, decision, required_outcome, introduced_threads, resolved_threads}. "
                "Keep 6-10 scenes if possible; align to the provided steps. Each scene must end having achieved its required_outcome or clearly fail and escalate an open thread."
            )
            user = (
                f"Chapter {num}: {title}\n"
                f"Steps: {json.dumps(steps, ensure_ascii=False)}\n"
                f"Summary: {summary}\n"
                f"Characters: {json.dumps(chars, ensure_ascii=False)}\n"
                f"Relationships: {json.dumps(rels, ensure_ascii=False)}\n"
                f"Environment: {json.dumps(env, ensure_ascii=False)}\n"
                f"Story Arc: {json.dumps(arc, ensure_ascii=False)}\n"
                f"Objects: {json.dumps(objs, ensure_ascii=False)}\n"
            )
            text = client.chat(
                model=CONFIG.ai_model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=max(0.4, CONFIG.ai_temperature - 0.1),
                top_p=CONFIG.ai_top_p,
                max_tokens=min(2048, CONFIG.ai_max_tokens or 2048),
            )
            text = LLMClient.clean_text(text)
            data = json.loads(self._sanitize_json_array(text) or text)
            if isinstance(data, list):
                return data
        except Exception:
            return []
        return []

    # Extract updated continuity state from scene text
    def _extract_scene_state(self, scene_text: str, state_before: dict) -> dict:
        try:
            client = LLMClient(CONFIG.ai_base_url, CONFIG.ai_api_key or None, CONFIG.ai_timeout)
            system = (
                "Extract updated continuity state as STRICT JSON with keys: "
                "characters, locations, open_threads, continuity_flags, last_paragraph."
            )
            user = (
                f"State before: {json.dumps(state_before, ensure_ascii=False)}\n"
                f"Scene text:\n{scene_text}\n"
            )
            text = client.chat(
                model=CONFIG.ai_model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=max(0.2, CONFIG.ai_temperature - 0.3),
                top_p=CONFIG.ai_top_p,
                max_tokens=min(1024, CONFIG.ai_max_tokens or 1024),
            )
            text = LLMClient.clean_text(text)
            data = json.loads(self._sanitize_json_array(text) or text)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return state_before

    def _derive_and_save_writing_style(self, premise: str, outline_json: str) -> None:
        self._pump()
        client = LLMClient(CONFIG.ai_base_url, CONFIG.ai_api_key or None, CONFIG.ai_timeout)
        system = (
            "You are a precise writing-style analyst."
            " Derive a concise, actionable 'Writing Style' guide for the novel."
            " Output plain text only (no JSON, no markdown headings)."
        )
        user = (
            "Based on the premise and the high-level outline, infer the most appropriate writing style for the novel.\n"
            "Cover voice, tense, point of view, pacing, diction, sentence rhythm, tone, dialogue style, and any notable constraints (British English, dash/hyphen avoidance).\n"
            "Be specific but compactâ€”around 200-400 words.\n\n"
            f"Premise:\n{premise}\n\nOutline JSON (truncated if needed):\n{outline_json[:CONFIG.ai_context_window//4]}\n"
        )
        text = client.chat(
            model=CONFIG.ai_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=max(0.3, CONFIG.ai_temperature - 0.2),
            top_p=CONFIG.ai_top_p,
            max_tokens=min(1024, CONFIG.ai_max_tokens or 1024),
        )
        text = LLMClient.clean_text(text)
        # Ensure Novel style root and a 'Writing style' note
        h_style_root = self._ensure_root_named("Novel style", nwItemClass.CUSTOM)
        if not h_style_root:
            return
        # Find existing first note under Novel style named 'Writing style', else create
        target = None
        for it in SHARED.project.tree:
            if it.isFileType() and it.itemParent == h_style_root and it.itemName.strip().lower() == "writing style":
                target = it.itemHandle
                break
        if not target:
            target = SHARED.project.newFile(self.tr("Writing style"), h_style_root)
        if target:
            SHARED.project.writeNewFile(target, 2, False, text.strip())
            self._pump([h_style_root])

    def _get_style_text(self) -> str:
        for it in SHARED.project.tree:
            if it.isRootType() and it.itemName.strip().lower() == "novel style":
                # first file child
                for jt in SHARED.project.tree:
                    if jt.isFileType() and jt.itemParent == it.itemHandle:
                        txt = SHARED.project.storage.getDocumentText(jt.itemHandle)
                        # strip heading
                        if txt:
                            k = txt.find("\n")
                            return txt[k+1:] if k >= 0 else txt
        return ""

    def _extract_json_from_note(self, text: str) -> dict | None:
        if not text:
            return None
        i = text.find("{")
        j = text.rfind("}")
        if i == -1 or j == -1 or j <= i:
            return None
        candidate = text[i:j+1]
        try:
            return json.loads(candidate)
        except Exception:
            return None

    def _ensure_novel_root(self) -> str | None:
        # Prefer root named 'Novel', else create
        for it in SHARED.project.tree:
            if it.isRootType() and it.itemName.strip().lower() == "novel":
                return it.itemHandle
        try:
            return SHARED.project.tree.create("Novel", None, nwItemType.ROOT, itemClass=nwItemClass.NOVEL)
        except Exception:
            return None

    def _on_write_chapters(self) -> None:
        if not SHARED.hasProject:
            return
        # Load detailed chapter notes under Outline root
        outline_root = self._ensure_outline_root()
        if not outline_root:
            return
        # Collect chapter detail notes
        chapter_notes: list[tuple[int, str, str]] = []  # (num, title, json_text)
        for it in SHARED.project.tree:
            if it.isFileType() and it.itemParent == outline_root and it.itemName.lower().startswith("chapter "):
                txt = SHARED.project.storage.getDocumentText(it.itemHandle)
                if not txt:
                    continue
                data = self._extract_json_from_note(txt)
                if not isinstance(data, dict):
                    continue
                try:
                    num = int(data.get("chapter"))
                except Exception:
                    continue
                title = data.get("title") or it.itemName
                chapter_notes.append((num, title, json.dumps(data, ensure_ascii=False)))
        chapter_notes.sort(key=lambda x: x[0])
        if not chapter_notes:
            # Fall back to high-level outline JSON
            raw = self._sanitize_json_array(self._output.toPlainText()) or self._output.toPlainText().strip()
            try:
                high = json.loads(raw)
            except Exception:
                return
            for ch in high:
                num = int(ch.get("number", 0))
                if not num:
                    continue
                title = ch.get("title") or f"Chapter {num}"
                detail = {
                    "chapter": num,
                    "title": title,
                    "step_plan": ch.get("beats", []) or [],
                    "summary": ch.get("summary", ""),
                    "relationships": [],
                    "environment": [],
                    "story_arc": [],
                    "characters": [],
                    "objects": [],
                    "last_two_paragraphs": [],
                }
                chapter_notes.append((num, title, json.dumps(detail, ensure_ascii=False)))

        style_text = self._get_style_text()
        novel_root = self._ensure_novel_root()
        if not novel_root:
            return

        client = LLMClient(CONFIG.ai_base_url, CONFIG.ai_api_key or None, CONFIG.ai_timeout)

        prev_paragraph = ""
        for num, title, payload in chapter_notes:
            data = json.loads(payload)
            steps = data.get("step_plan") or []
            if not steps:
                steps = data.get("beats") or []
            chapter_summary = data.get("summary", "")
            relationships = data.get("relationships", [])
            environment = data.get("environment", [])
            story_arc = data.get("story_arc", [])
            characters = data.get("characters", [])
            objects = data.get("objects", [])

            target_words = 4800
            content_parts: list[str] = []
            word_count = 0

            # Try planned scenes with structured continuity first
            plan = self._plan_chapter_scenes(num, title, steps, chapter_summary, characters, relationships, environment, story_arc, objects)
            wrote_planned = False
            if plan:
                state = {"open_threads": [], "continuity_flags": {}, "characters": characters, "locations": environment}
                for scene in plan:
                    cont = prev_paragraph.strip() if prev_paragraph else ""
                    system = (
                        "You are a professional novelist. Write vivid, coherent prose in British English."
                        " Avoid em dashes, en dashes, and hyphens; prefer commas, spaces, or ellipses."
                        " Maintain tight continuity from the prior paragraph when provided."
                        " Do not restate already established facts in this chapter unless the scene requires it."
                        " End the scene achieving the required outcome or clearly failing and escalating an open thread."
                        " Output 2–5 paragraphs of story text only."
                    )
                    user = (
                        f"Chapter {num}: {title}\n"
                        f"Scene Spec: {json.dumps(scene, ensure_ascii=False)}\n"
                        f"Chapter summary: {chapter_summary}\n"
                        f"Characters: {json.dumps(characters, ensure_ascii=False)}\n"
                        f"Relationships: {json.dumps(relationships, ensure_ascii=False)}\n"
                        f"Environment: {json.dumps(environment, ensure_ascii=False)}\n"
                        f"Story Arc: {json.dumps(story_arc, ensure_ascii=False)}\n"
                        f"Objects: {json.dumps(objects, ensure_ascii=False)}\n"
                        f"Style guidance (soft): {style_text}\n"
                        f"State before: {json.dumps(state, ensure_ascii=False)}\n"
                        f"Prior paragraph (continue seamlessly if present): {cont if cont else '(none)'}\n"
                        "Write rich, immersive prose. No headings, no commentary, plain text only."
                    )
                    text = client.chat(
                        model=CONFIG.ai_model,
                        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                        temperature=CONFIG.ai_temperature,
                        top_p=CONFIG.ai_top_p,
                        max_tokens=min(2048, CONFIG.ai_max_tokens or 2048),
                    )
                    text = LLMClient.clean_text(text)
                    chunk = text.strip()
                    content_parts.append(chunk)
                    # Extract new state and update
                    try:
                        state = self._extract_scene_state(chunk, state)
                    except Exception:
                        pass
                    paras = [p for p in chunk.split("\n\n") if p.strip()]
                    if paras:
                        prev_paragraph = paras[-1]
                    word_count += len(chunk.split())
                    self._pump()
                wrote_planned = True

            if not wrote_planned:
                for idx, step in enumerate(steps):
                    # Build continuity context
                    cont = prev_paragraph.strip() if prev_paragraph else ""
                    system = (
                    "You are a professional novelist. Write vivid, coherent prose in British English."
                    " Avoid em dashes, en dashes, and hyphens; prefer commas, spaces, or ellipses."
                    " Maintain tight continuity from the prior paragraph when provided."
                    " Output 2-4 paragraphs of story text only."
                )
                    user = (
                    f"Chapter {num}: {title}\n"
                    f"Step: {step}\n"
                    f"Chapter summary: {chapter_summary}\n"
                    f"Characters: {json.dumps(characters, ensure_ascii=False)}\n"
                    f"Relationships: {json.dumps(relationships, ensure_ascii=False)}\n"
                    f"Environment: {json.dumps(environment, ensure_ascii=False)}\n"
                    f"Story Arc: {json.dumps(story_arc, ensure_ascii=False)}\n"
                    f"Objects: {json.dumps(objects, ensure_ascii=False)}\n"
                    f"Style guidance (soft): {style_text}\n"
                    f"Prior paragraph (continue seamlessly if present): {cont if cont else '(none)'}\n"
                    "Write rich, immersive prose. No headings, no commentary, plain text only."
                )
                    text = client.chat(
                    model=CONFIG.ai_model,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                    temperature=CONFIG.ai_temperature,
                    top_p=CONFIG.ai_top_p,
                    max_tokens=min(2048, CONFIG.ai_max_tokens or 2048),
                )
                    chunk = text.strip()
                    content_parts.append(chunk)
                    # Update continuity
                    paras = [p for p in chunk.split("\n\n") if p.strip()]
                    if paras:
                        prev_paragraph = paras[-1]
                    word_count += len(chunk.split())
            # Top-up if below target
            max_topups = 6
            while word_count < target_words and max_topups > 0:
                system = (
                    "You are a professional novelist. Expand the chapter with an additional scene that fits the outline and style."
                    " British English; avoid dashes/hyphens; plain text only. 2â€“4 paragraphs, continue seamlessly."
                )
                user = (
                    f"Chapter {num}: {title}\n"
                    f"Chapter summary: {chapter_summary}\n"
                    f"Style (soft): {style_text}\n"
                    f"Continue from: {prev_paragraph}\n"
                )
                text = client.chat(
                    model=CONFIG.ai_model,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                    temperature=max(0.9, CONFIG.ai_temperature),
                    top_p=CONFIG.ai_top_p,
                    max_tokens=min(2048, CONFIG.ai_max_tokens or 2048),
                )
                text = LLMClient.clean_text(text)
                chunk = text.strip()
                content_parts.append(chunk)
                paras = [p for p in chunk.split("\n\n") if p.strip()]
                if paras:
                    prev_paragraph = paras[-1]
                word_count += len(chunk.split())
                max_topups -= 1

            full_text = "\n\n".join(content_parts).strip()
            ch_label = f"Chapter {num:02d} - {title}"
            h = SHARED.project.newFile(ch_label, novel_root)
            if h:
                SHARED.project.writeNewFile(h, 2, True, full_text)
        # Refresh novel root when done
        SHARED.project.tree.refreshItems([novel_root])

    def _on_full_pipeline(self) -> None:
        try:
            self._on_generate()
            from PyQt6.QtWidgets import QApplication
            QApplication.processEvents()
            self._on_create()
            QApplication.processEvents()
            self._on_create_chapter_notes()
            QApplication.processEvents()
            self._on_write_chapters()
            QApplication.processEvents()
        except Exception:
            pass

    def _sanitize_json_array(self, text: str) -> str:
        """Attempt to extract a single JSON array from arbitrary text.
        - Strips markdown/code fences and headings.
        - Returns the best-effort JSON array string, or empty on failure.
        """
        if not text:
            return ""
        s = text.strip()
        # Remove common markdown fences and headings
        lines = [ln for ln in s.splitlines() if not ln.strip().startswith(("## ", "# ", "```"))]
        s = "\n".join(lines)
        i = s.find("[")
        j = s.rfind("]")
        if i == -1 or j == -1 or j <= i:
            return ""
        candidate = s[i:j+1].strip()
        # Quick sanity: must start '[' end ']'
        if not (candidate.startswith("[") and candidate.endswith("]")):
            return ""
        try:
            json.loads(candidate)
            return candidate
        except Exception:
            # Best-effort: try trimming trailing closing brackets
            k = candidate.rfind("]")
            while k > 0:
                try:
                    json.loads(candidate[:k+1])
                    return candidate[:k+1]
                except Exception:
                    k = candidate.rfind("]", 0, k)
        return ""

    def _ensure_outline_root(self) -> str | None:
        # Find existing root named 'Outline'
        for it in SHARED.project.tree:
            if it.isRootType() and it.itemName.strip().lower() == "outline":
                return it.itemHandle
        # Create a new custom root named 'Outline'
        try:
            handle = SHARED.project.tree.create("Outline", None, nwItemType.ROOT, itemClass=nwItemClass.CUSTOM)
            return handle
        except Exception:
            return None

    def _ensure_root_named(self, name: str, itemClass: nwItemClass) -> str | None:
        nlow = name.strip().lower()
        for it in SHARED.project.tree:
            if it.isRootType() and it.itemName.strip().lower() == nlow:
                return it.itemHandle
        try:
            return SHARED.project.tree.create(name, None, nwItemType.ROOT, itemClass=itemClass)
        except Exception:
            return None

    @staticmethod
    def _beats_24() -> str:
        return (
            "Chapter 1: Hook: [Protagonist] in their ordinary world reveals a compelling want and a nagging [Flaw].\n"
            "Chapter 2: Spark: A disturbance hints that [Goal] might be possibleâ€”or peril is coming.\n"
            "Chapter 3: Inciting Incident: An unavoidable event ties [Protagonist] to the central problem.\n"
            "Chapter 4: Refusal & Cost: They hesitate; we see what it will cost to pursue [Goal].\n"
            "Chapter 5: First Stakes: Early attempt backfires, exposing reach of [Antagonist/Force].\n"
            "Chapter 6: Point of No Return: A decisive choice commits [Protagonist] to the path.\n\n"
            "Chapter 7: New World: Enter unfamiliar arena; rules and allies/rivals emerge.\n"
            "Chapter 8: Early Wins, Hidden Traps: Small success breeds confidence while planting future problems.\n"
            "Chapter 9: Pressure Mounts: Subplot A complicates; resources or trust begin to fray.\n"
            "Chapter 10: Mirror of the Flaw: A setback shows how [Flaw] endangers the mission.\n"
            "Chapter 11: Closing In: [Antagonist/Force] adapts; the net tightens.\n"
            "Chapter 12: Midpoint Twist: A shocking truth flips the stakes or reframes the real objective.\n\n"
            "Chapter 13: Replan: With new intel, they form a bolder, riskier strategy.\n"
            "Chapter 14: Escalation: Subplot B collides with main plot; consequences hit home.\n"
            "Chapter 15: Betrayal/Breakage: An ally fails or a system cracks; trust erodes.\n"
            "Chapter 16: Sacrifice Begins: To continue, [Protagonist] gives up something meaningful.\n"
            "Chapter 17: Countdown: Time pressure forces reckless action; costs compound.\n"
            "Chapter 18: All-Is-Lost Twist: A crushing reversal proves the current plan cannot work.\n\n"
            "Chapter 19: Dark Night of the Soul: Alone with the wreckage, [Protagonist] confronts [Flaw] and finds the thematic key.\n"
            "Chapter 20: Final Plan: A simple, elegant approach born from growthâ€”using what was learned.\n"
            "Chapter 21: Storming the Gates: Execution begins; subplots resolve to clear the runway.\n"
            "Chapter 22: Clash & Revelation: Direct confrontation with [Antagonist/Force]; final twist unlocks victory.\n"
            "Chapter 23: Resolution of Stakes: The external problem ends; the personal arc lands.\n"
            "Chapter 24: Aftermath & Echo: A brief denouement shows the new normal and echoes the [Theme]."
        )
