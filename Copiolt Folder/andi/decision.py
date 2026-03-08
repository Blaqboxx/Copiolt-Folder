# Decision-making logic for Andi
import re
import uuid
from datetime import datetime, timezone


class DecisionEngine:
    """Hybrid rule + scoring decision engine with lightweight context awareness."""

    SUPPORTED_MODES = {
        "clone": "Mirrors user style and recent successful patterns.",
        "swarm": "Generates and ranks multiple action candidates.",
        "neural": "Leans on memory/context for continuity.",
        "coach": "Goal-first behavior with proactive guidance.",
        "pleaser_guard": "Blocks over-compliance and asks for safer clarification.",
    }

    MODE_ALIASES = {
        "clone": "clone",
        "1": "clone",
        "swarm": "swarm",
        "2": "swarm",
        "neural": "neural",
        "neural link": "neural",
        "4": "neural",
        "3": "pleaser_guard",
        "pleaser": "pleaser_guard",
        "guard": "pleaser_guard",
        "pleaser_guard": "pleaser_guard",
        "coach": "coach",
        "executive coach": "coach",
        "5": "coach",
    }

    # === CONFIDENCE BANDS ===
    # >0.85  = direct normal route
    # 0.65–0.85 = ask confirmation
    # <0.65  = safe fallback
    CONFIDENCE_DIRECT = 0.85
    CONFIDENCE_CONFIRM = 0.65

    # === TOOL MANIFEST ===
    # Declarative intent definitions.  The matching loop in
    # _intent_candidates() iterates this list instead of hard-coding
    # one regex-block per intent.
    #
    # Fields:
    #   intent            - canonical intent name (stable identifier)
    #   patterns          - regex trigger(s); matched against normalised input
    #   base_confidence   - confidence when pattern matches but no entities
    #   entity_confidence - confidence when entities are successfully extracted
    #   extractor         - method name(self, raw_text, state) -> dict | None
    #   reason            - human-readable match explanation
    #   requires_sentinel - whether execution passes through Security Sentinel
    #   risk_level        - 0=safe 1=low 2=medium 3=high
    #   write_mode        - (optional) "create" | "append" for filesystem contract
    #   clarify_message   - (optional) prompt shown when confidence is low
    TOOL_MANIFEST = [
        # --- Mode commands ---
        {
            "intent": "set_mode",
            "patterns": [r"\bmode\s+.+"],
            "base_confidence": 0.75,
            "entity_confidence": 0.99,
            "extractor": "_extract_mode_entities",
            "reason": "Mode switch request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "list_modes",
            "patterns": [r"\b(list modes|show modes|available modes)\b"],
            "base_confidence": 0.98,
            "entity_confidence": 0.98,
            "extractor": None,
            "reason": "Mode list request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "mode_status",
            "patterns": [r"\b(what mode|current mode|mode status)\b"],
            "base_confidence": 0.97,
            "entity_confidence": 0.97,
            "extractor": None,
            "reason": "Mode status request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        # --- System commands ---
        {
            "intent": "quit",
            "patterns": [r"\b(quit|exit|shutdown|stop)\b"],
            "base_confidence": 0.99,
            "entity_confidence": 0.99,
            "extractor": None,
            "reason": "Quit keyword matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "greet",
            "patterns": [r"\b(hello|hi|hey|good morning|good afternoon|good evening)\b"],
            "base_confidence": 0.95,
            "entity_confidence": 0.95,
            "extractor": None,
            "reason": "Greeting phrase matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "time",
            "patterns": [r"\b(time|what time)\b"],
            "base_confidence": 0.92,
            "entity_confidence": 0.92,
            "extractor": None,
            "reason": "Time request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "date",
            "patterns": [r"\b(date|today|what day)\b"],
            "base_confidence": 0.9,
            "entity_confidence": 0.9,
            "extractor": None,
            "reason": "Date request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "help",
            "patterns": [r"\b(help|what can you do|commands)\b"],
            "base_confidence": 0.93,
            "entity_confidence": 0.93,
            "extractor": None,
            "reason": "Help request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "version",
            "patterns": [r"\b(version|about|build|release)\b"],
            "base_confidence": 0.95,
            "entity_confidence": 0.95,
            "extractor": None,
            "reason": "Version/about request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "status",
            "patterns": [r"\b(status|state|how are you)\b"],
            "base_confidence": 0.8,
            "entity_confidence": 0.8,
            "extractor": None,
            "reason": "Status request matched",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        # --- Operational tools ---
        {
            "intent": "open_app",
            "patterns": [r"\b(open|launch|start)\b"],
            "base_confidence": 0.45,
            "entity_confidence": 0.82,
            "extractor": "_extract_open_app_entities",
            "reason": "Open/launch command pattern",
            "requires_sentinel": False,
            "risk_level": 1,
            "clarify_message": "Which app should I open?",
        },
        {
            "intent": "web_search",
            "patterns": [r"\b(search|find|look up|lookup)\b"],
            "base_confidence": 0.5,
            "entity_confidence": 0.86,
            "extractor": "_extract_search_entities",
            "reason": "Search command pattern",
            "requires_sentinel": False,
            "risk_level": 0,
            "clarify_message": "What should I search for?",
        },
        {
            "intent": "remember",
            "patterns": [r"\b(remember|note|save)\b"],
            "base_confidence": 0.5,
            "entity_confidence": 0.84,
            "extractor": "_extract_remember_entities",
            "reason": "Memory command pattern",
            "requires_sentinel": False,
            "risk_level": 0,
            "clarify_message": "What would you like me to remember?",
        },
        {
            "intent": "recall",
            "patterns": [r"\b(recall|what did i say|history|last command)\b"],
            "base_confidence": 0.82,
            "entity_confidence": 0.82,
            "extractor": None,
            "reason": "Recall/history pattern",
            "requires_sentinel": False,
            "risk_level": 0,
        },
        {
            "intent": "calculate",
            "patterns": [r"\b(calculate|what is)\b"],
            "base_confidence": 0.45,
            "entity_confidence": 0.8,
            "extractor": "_extract_math_entities",
            "reason": "Calculation pattern",
            "requires_sentinel": False,
            "risk_level": 0,
            "clarify_message": "Please provide a math expression, for example: calculate 12 * 8",
        },
        # --- Filesystem tools (governed by Security Sentinel) ---
        {
            "intent": "filesystem_write",
            "patterns": [r"\b(create|write|make|save)\b.*\b(file|note|txt|log)\b"],
            "base_confidence": 0.45,
            "entity_confidence": 0.88,
            "extractor": "_extract_file_target_entities",
            "reason": "File creation request matched",
            "requires_sentinel": True,
            "risk_level": 1,
            "write_mode": "create",
        },
        {
            "intent": "filesystem_append",
            "patterns": [r"\b(append|add to|update)\b.*\b(file|note|txt|log)\b"],
            "base_confidence": 0.45,
            "entity_confidence": 0.86,
            "extractor": "_extract_file_target_entities",
            "reason": "File append request matched",
            "requires_sentinel": True,
            "risk_level": 1,
            "write_mode": "append",
        },
        {
            "intent": "filesystem_overwrite",
            "patterns": [r"\b(overwrite|replace)\b.*\b(file|note|txt|log)\b"],
            "base_confidence": 0.45,
            "entity_confidence": 0.87,
            "extractor": "_extract_file_target_entities",
            "reason": "File overwrite request matched",
            "requires_sentinel": True,
            "risk_level": 2,
        },
        {
            "intent": "filesystem_read",
            "patterns": [r"\b(read|show|cat|display|view|print)\b.*\b(file|note|txt|log|contents?)\b"],
            "base_confidence": 0.45,
            "entity_confidence": 0.88,
            "extractor": "_extract_read_target_entities",
            "reason": "File read request matched",
            "requires_sentinel": True,
            "risk_level": 1,
        },
    ]

    # O(1) lookup by intent name
    _MANIFEST_BY_INTENT = {s["intent"]: s for s in TOOL_MANIFEST}

    def __init__(self):
        self._threshold = 0.55

    def _normalize(self, text):
        return (text or "").strip().lower()

    def _extract_open_app(self, text):
        match = re.search(r"(?:open|launch|start)\s+(.+)$", text, re.IGNORECASE)
        if not match:
            return {}
        app_name = match.group(1).strip()
        return {"app": app_name}

    def _extract_search(self, text, state):
        match = re.search(r"(?:search|find|look up|lookup)\s+(.+)$", text, re.IGNORECASE)
        if match:
            return {"query": match.group(1).strip()}

        # Lightweight pronoun resolution for follow-up commands like "search it".
        if re.search(r"\b(search|find|look up|lookup)\s+(it|that|this)\b", text, re.IGNORECASE):
            history = (state or {}).get("history", [])
            for item in reversed(history[-10:]):
                entities = item.get("entities") or {}
                query = entities.get("query")
                if query:
                    return {"query": query}
        return {}

    def _extract_remember(self, text):
        match = re.search(r"(?:remember|note|save)\s+(.+)$", text, re.IGNORECASE)
        return {"note": match.group(1).strip()} if match else {}

    def _extract_math(self, text):
        # Keep this deliberately strict to avoid arbitrary eval abuse.
        expr = text.replace("calculate", "").replace("what is", "").strip()
        if re.fullmatch(r"[0-9\s\+\-\*/\(\)\.]+", expr):
            return {"expression": expr}
        return {}

    def _extract_file_target(self, text):
        """Extract target filename and optional content for filesystem_write/append."""
        # Patterns: "create note ideas.txt", "write file notes/today.txt with ..."
        # "append to file notes/ideas.txt with ..."
        match = re.search(
            r"(?:create|write|make|save|append(?:\s+to)?)"
            r"\s+(?:a\s+)?(?:file\s+|note\s+|notes?\s+for\s+)?"
            r"([\w\-/]+\.\w+)"
            r"(?:\s+(?:with|containing|content|about|for)\s+(.+))?",
            text, re.IGNORECASE,
        )
        if match:
            target = match.group(1).strip()
            content = (match.group(2) or "").strip()
            # Default to notes/ safe directory if no directory given
            if "/" not in target:
                target = f"notes/{target}"
            return {"target": target, "content": content}

        # Simpler pattern: "create a note for today's architecture ideas"
        match2 = re.search(
            r"(?:create|write|make)\s+(?:a\s+)?note\s+(?:for|about)\s+(.+)$",
            text, re.IGNORECASE,
        )
        if match2:
            slug = re.sub(r"[^\w]+", "_", match2.group(1).strip().lower())[:60]
            return {"target": f"notes/{slug}.txt", "content": match2.group(1).strip()}

        return {}

    def _extract_read_target(self, text):
        """Extract target path for filesystem_read."""
        match = re.search(
            r"(?:read|show|cat|display|open|view|print)"
            r"\s+(?:the\s+)?(?:file\s+|contents?\s+(?:of\s+)?)?"
            r"([\w\-/]+\.\w+)",
            text, re.IGNORECASE,
        )
        if match:
            target = match.group(1).strip()
            if "/" not in target:
                target = f"notes/{target}"
            return {"target": target}
        return {}

    def _extract_mode(self, text):
        normalized = self._normalize(text)
        match = re.search(r"\bmode\s+(.+)$", normalized)
        if not match:
            return None
        raw = match.group(1).strip()
        return self.MODE_ALIASES.get(raw, raw)

    # --- Manifest adapter extractors (uniform signature) ---------------

    def _extract_mode_entities(self, text, state):
        mode = self._extract_mode(text)
        if not mode:
            return {}
        conf = 0.99 if mode in self.SUPPORTED_MODES else 0.75
        return {"mode": mode, "_confidence": conf}

    def _extract_open_app_entities(self, text, state):
        return self._extract_open_app(text)

    def _extract_search_entities(self, text, state):
        return self._extract_search(text, state)

    def _extract_remember_entities(self, text, state):
        return self._extract_remember(text)

    def _extract_math_entities(self, text, state):
        return self._extract_math(self._normalize(text))

    def _extract_file_target_entities(self, text, state):
        return self._extract_file_target(text)

    def _extract_read_target_entities(self, text, state):
        return self._extract_read_target(text)

    def _contains_unsafe_pattern(self, text):
        # Lightweight risk patterns used by pleaser_guard mode.
        patterns = [
            r"\b(delete|remove|wipe|format)\b",
            r"\b(password|secret|private key|token)\b",
            r"\b(exploit|hack|bypass)\b",
            r"\b(download and run|execute this)\b",
        ]
        return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)

    def _active_mode(self, state):
        mode = (state or {}).get("active_mode", "swarm")
        mode = (mode or "swarm").strip().lower()
        return mode if mode in self.SUPPORTED_MODES else "swarm"

    def _intent_candidates(self, user_input, state):
        """Match user input against TOOL_MANIFEST and return scored candidates."""
        text = self._normalize(user_input)
        candidates = []

        for spec in self.TOOL_MANIFEST:
            if not any(re.search(p, text, re.IGNORECASE) for p in spec["patterns"]):
                continue

            entities = {}
            if spec.get("extractor"):
                entities = getattr(self, spec["extractor"])(user_input, state)

            # Extractor may return _confidence to override both bands
            override = entities.pop("_confidence", None)
            if override is not None:
                confidence = override
            elif entities:
                confidence = spec["entity_confidence"]
            else:
                confidence = spec["base_confidence"]

            candidates.append({
                "intent": spec["intent"],
                "base_confidence": float(confidence),
                "entities": entities,
                "reason": spec["reason"],
            })

        if not candidates:
            candidates.append({
                "intent": "idle",
                "base_confidence": 0.2,
                "entities": {},
                "reason": "No explicit intent matched",
            })

        return candidates

    def _score(self, candidate, state, mode):
        score = candidate["base_confidence"]
        intent = candidate["intent"]
        entities = candidate.get("entities") or {}
        text = self._normalize((state or {}).get("_current_input", ""))

        # Encourage decisions with concrete entities.
        if entities:
            score += 0.06

        # Context boost for recurring successful intents.
        stats = (state or {}).get("intent_stats", {})
        stat = stats.get(intent) or {}
        successes = int(stat.get("successes", 0) or 0)
        attempts = int(stat.get("attempts", 0) or 0)
        if attempts > 0:
            success_rate = successes / max(attempts, 1)
            score += min(0.12, success_rate * 0.12)

        # Recency signal: boost if same intent was just used successfully.
        history = (state or {}).get("history", [])
        if history:
            last = history[-1]
            if last.get("intent") == intent and bool(last.get("success")):
                score += 0.04

        # Mode-specific behavior tuning.
        if mode == "clone":
            # Emphasize recently successful intent patterns to mirror user routine.
            if history:
                recent_intents = [h.get("intent") for h in history[-5:] if h.get("success")]
                if intent in recent_intents:
                    score += 0.08

        elif mode == "swarm":
            # Keep candidate diversity by softly boosting feasible operational intents.
            if intent in {"web_search", "open_app", "remember", "calculate", "help", "status"}:
                score += 0.03

        elif mode == "neural":
            # Heavy context continuity.
            if history:
                if intent == history[-1].get("intent"):
                    score += 0.1
            if text in {"it", "that", "this"}:
                score += 0.08

        elif mode == "coach":
            # Bias toward planning/support intents for ambiguous commands.
            if intent in {"help", "status", "remember", "recall"}:
                score += 0.08
            if intent == "idle":
                score += 0.1

        elif mode == "pleaser_guard":
            # Downgrade risky operational intents when text appears unsafe.
            if self._contains_unsafe_pattern(text) and intent in {"open_app", "web_search"}:
                score -= 0.25
            if self._contains_unsafe_pattern(text) and intent == "clarify":
                score += 0.2

        return max(0.0, min(score, 0.99))

    def _clarification_message(self, top_candidate, mode):
        if mode == "pleaser_guard":
            return "I need a safer, more specific request before I proceed."
        intent = top_candidate.get("intent", "unknown")
        spec = self._MANIFEST_BY_INTENT.get(intent, {})
        return spec.get("clarify_message",
                        "I am not fully sure what you want. Could you rephrase?")

    # --- session helpers ------------------------------------------------

    @staticmethod
    def _new_trace_id() -> str:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        return f"trace-{ts}-{uuid.uuid4().hex[:12]}"

    @staticmethod
    def _confidence_band(score: float) -> str:
        """Classify score into a named confidence band."""
        if score >= DecisionEngine.CONFIDENCE_DIRECT:
            return "direct"       # proceed without confirmation
        if score >= DecisionEngine.CONFIDENCE_CONFIRM:
            return "confirm"      # ask user to confirm
        return "fallback"         # safe fallback / clarify

    # --- main entry point ----------------------------------------------

    def decide(self, context):
        """Return a structured decision dict for downstream policy and execution.

        Now includes:
        - trace_id   — inherited from context or freshly minted
        - session_id — inherited from context or freshly minted
        - confidence_band — "direct" | "confirm" | "fallback"
        """
        user_input = (context or {}).get("user_input", "")
        state = (context or {}).get("state", {}) or {}
        trace_id = (context or {}).get("trace_id") or self._new_trace_id()
        session_id = (context or {}).get("session_id") or state.get("session_id") or f"sess-{uuid.uuid4().hex[:8]}"
        score_state = dict(state)
        mode = self._active_mode(state)
        # Internal field for scoring logic, not persisted by storage helpers.
        score_state["_current_input"] = user_input

        candidates = self._intent_candidates(user_input, score_state)
        scored = []
        for cand in candidates:
            score = self._score(cand, score_state, mode)
            scored.append({**cand, "score": round(score, 4)})

        scored.sort(key=lambda item: item["score"], reverse=True)
        top = scored[0]

        band = self._confidence_band(top["score"])

        # Mode-specific threshold override (backward compat)
        threshold = 0.5 if mode == "swarm" else self._threshold
        if mode == "pleaser_guard" and self._contains_unsafe_pattern(user_input):
            threshold = 0.75

        # Band-driven routing: "fallback" always clarifies;
        # "confirm" clarifies unless the legacy threshold already passes.
        requires_clarification = (
            band == "fallback"
            or (band == "confirm" and top["score"] < threshold)
        )

        common = {
            "trace_id": trace_id,
            "session_id": session_id,
            "confidence_band": band,
            "mode": mode,
            "candidates": [
                {"intent": c["intent"], "score": c["score"]}
                for c in scored[:3]
            ],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # --- Filesystem intent package enrichment (contract v1) ---
        _spec = self._MANIFEST_BY_INTENT.get(top["intent"], {})
        if _spec.get("write_mode"):
            ents = top.get("entities") or {}
            common["write_mode"] = _spec["write_mode"]
            common["requested_path"] = ents.get("target", "")
            common["content"] = ents.get("content", "")
            common["origin"] = "ANDIE"

        if requires_clarification:
            return {
                "intent": "clarify",
                "action": "clarify",
                "entities": top.get("entities", {}),
                "confidence": top["score"],
                "requires_clarification": True,
                "message": self._clarification_message(top, mode),
                "reason": f"Low confidence top-intent '{top['intent']}'",
                **common,
            }

        return {
            "intent": top["intent"],
            "action": top["intent"],
            "entities": top.get("entities", {}),
            "confidence": top["score"],
            "requires_clarification": False,
            "message": "",
            "reason": top.get("reason", ""),
            **common,
        }
