#!/usr/bin/env python3
import json
import os
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from flask import Flask, jsonify, redirect, request, render_template_string, session

from grok_client import GrokConfigError, grok_chat, grok_complete
from security import APP_PASSWORD, LOGIN_HTML, check_coach_rate_limit, init_app as init_security

app = Flask(__name__)
_ENV_FILE = Path(__file__).parent / ".env"


def load_dotenv_file():
    if not _ENV_FILE.exists():
        return
    for line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv_file()
init_security(app)
_DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).parent))
_DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = _DATA_DIR / "notebook.db"
PROFILE_FILE = _DATA_DIR / "my_profile.md"

STARTER_DATA = [
  {"wrong":"emeraald","correct":"Emerald","category":"spelling","context":"business","noteEN":"Capitalize sponsorship-level names. It is e-m-e-r-a-l-d, with no double 'a'.","noteZH":"等級名稱要大寫；沒有兩個 a，是 e-m-e-r-a-l-d。","source":"OCP Korea email"},
  {"wrong":"avaiable","correct":"available","category":"spelling","context":"business","noteEN":"Spelled a-vail-able ('vail' rhymes with 'mail'). You dropped an 'l'.","noteZH":"拼成 a-vail-able（vail 像 mail），你少了一個 l。","source":"OCP Korea email"},
  {"wrong":"regardingh","correct":"regarding","category":"spelling","context":"business","noteEN":"No 'h' on the end.","noteZH":"字尾沒有 h。","source":"OCP Korea email"},
  {"wrong":"thebackdrop","correct":"the backdrop","category":"spelling","context":"business","noteEN":"Two words — add a space.","noteZH":"兩個字，中間要空格。","source":"OCP Korea email"},
  {"wrong":"fonitures","correct":"furniture","category":"vocabulary","context":"business","noteEN":"It is 'furniture', and it is uncountable — never add 's'.","noteZH":"是 furniture，而且不可數，不加 s。","source":"OCP Korea email"},
  {"wrong":"chack","correct":"check","category":"spelling","context":"business","noteEN":"The vowel is 'e': check.","noteZH":"母音是 e：check。","source":"OCP Korea email"},
  {"wrong":"imporoe","correct":"improve","category":"spelling","context":"business","noteEN":"It is 'improve' (im-prove).","noteZH":"是 improve（im-prove）。","source":"OCP Korea email"},
  {"wrong":"ablity","correct":"ability","category":"spelling","context":"business","noteEN":"Needs an 'i' in the middle: a-bil-i-ty.","noteZH":"中間要有 i：a-bil-i-ty。","source":"OCP Korea email"},
  {"wrong":"fool","correct":"floor","category":"vocabulary","context":"business","noteEN":"'floor' = a level of a building. 'fool' = a silly person — a different word.","noteZH":"floor 是樓層；fool 是傻瓜，是完全不同的字。","source":"OCP Korea email"},
  {"wrong":"resive","correct":"reserve","category":"spelling","context":"business","noteEN":"It is 'reserve' (re-serve) = to book in advance.","noteZH":"是 reserve（re-serve），預先預訂。","source":"OCP Korea email"},
  {"wrong":"figout","correct":"figure out","category":"spelling","context":"casual","noteEN":"Two words: 'figure out'.","noteZH":"兩個字：figure out。","source":"OCP Korea chat"},
  {"wrong":"Coex","correct":"COEX","category":"spelling","context":"business","noteEN":"It is a venue name — write it in all caps: COEX.","noteZH":"這是場館名稱，全大寫：COEX。","source":"OCP Korea email"},
  {"wrong":"What;s","correct":"What's","category":"spelling","context":"casual","noteEN":"Use an apostrophe ', not a semicolon ;.","noteZH":"用撇號 '，不是分號 ;。","source":"OCP Korea chat"},
  {"wrong":"incould","correct":"including / include","category":"spelling","context":"casual","noteEN":"You meant 'include' or 'including'.","noteZH":"你要打的是 include 或 including。","source":"OCP Korea chat"},
  {"wrong":"Cause they already save the Ruby for us","correct":"Since they've already saved the Ruby for us","category":"grammar","context":"casual","noteEN":"In writing use 'Since/Because', not 'Cause'. Use the past tense 'saved'. Capitalize 'Ruby'.","noteZH":"書面用 Since/Because，不用 Cause；動詞用過去式 saved；Ruby 要大寫。","source":"OCP Korea chat"},
  {"wrong":"The following Image is come from your prospectus","correct":"The image below is taken from your prospectus","category":"grammar","context":"business","noteEN":"Never 'is come'. Use 'is taken from' or 'comes from'. 'image' is lowercase.","noteZH":"不能說 is come；用 is taken from 或 comes from；image 小寫。","source":"OCP Korea email"},
  {"wrong":"And is any meeting room in the same fool with the Ballroom?","correct":"Are there any meeting rooms on the same floor as the Ballroom?","category":"grammar","context":"business","noteEN":"'is any' to 'are there any'. 'in...with' to 'on the same floor as'. Avoid starting a sentence with 'And'.","noteZH":"is any → are there any；in...with → on the same floor as；句首盡量不用 And。","source":"OCP Korea email"},
  {"wrong":"which different between A and B","correct":"what the difference is between A and B","category":"grammar","context":"casual","noteEN":"Use 'what', not 'which'. 'difference' is a noun: 'what the difference is'.","noteZH":"用 what 不是 which；difference 是名詞：what the difference is。","source":"OCP Korea chat"},
  {"wrong":"check all english I text to you","correct":"check all the English I've sent you","category":"grammar","context":"casual","noteEN":"'English' is always capitalized. Use the past tense 'sent', not 'text to'.","noteZH":"English 永遠大寫；用過去式 sent，不是 text to。","source":"OCP Korea chat"},
  {"wrong":"During August 20. 21?","correct":"on August 20-21?","category":"grammar","context":"business","noteEN":"Dates take 'on', not 'during'. Use a dash between two dates: 20-21.","noteZH":"日期用 on，不用 during；兩個日期之間用破折號：20-21。","source":"OCP Korea email"},
  {"wrong":"What's sponsor prospectus means?","correct":"What does sponsor prospectus mean?","category":"grammar","context":"casual","noteEN":"Don't use What's and means together. Pick one: What does X mean?","noteZH":"What's 和 means 不能並用，二選一：What does X mean?。","source":"OCP Korea chat"},
  {"wrong":"Do we have the price for the backdrop?","correct":"Could you let us know the price for the backdrop?","category":"phrasing","context":"business","noteEN":"To ask the other party, say Could you let us know.... Do we have sounds like asking your own team.","noteZH":"問對方用 Could you let us know；Do we have 像在問自己團隊。","source":"OCP Korea email"},
  {"wrong":"Can we resive 2 for 1 30 people?","correct":"Can we reserve two rooms, each for about 30 people?","category":"phrasing","context":"business","noteEN":"2 for 1 reads like a buy-one-get-one promo. State the count and capacity clearly.","noteZH":"2 for 1 會被當成買一送一；要清楚講數量和容納人數。","source":"OCP Korea email"},
  {"wrong":"any 30 people meeting rooms","correct":"any meeting rooms for about 30 people","category":"phrasing","context":"business","noteEN":"A number+noun adjective is hyphenated and singular (30-person), but for about 30 people is more natural.","noteZH":"人數當形容詞要加連字號且單數（30-person）；更自然是 for about 30 people。","source":"OCP Korea email"},
  {"wrong":"Please help to get all the mistakes incould all text","correct":"Please help me find all the mistakes, including all the text","category":"phrasing","context":"casual","noteEN":"get to find. Add me after help. incould to including.","noteZH":"get → find；help 後面加 me；incould → including。","source":"OCP Korea chat"}
]


def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS mistakes (
            id TEXT PRIMARY KEY,
            wrong TEXT NOT NULL,
            correct TEXT NOT NULL,
            category TEXT NOT NULL,
            context TEXT NOT NULL DEFAULT 'unknown',
            note_en TEXT NOT NULL DEFAULT '',
            note_zh TEXT NOT NULL DEFAULT '',
            source TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'new',
            review_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS coach_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    # Add context column if upgrading from old schema
    try:
        conn.execute("ALTER TABLE mistakes ADD COLUMN context TEXT NOT NULL DEFAULT 'unknown'")
    except Exception:
        pass
    try:
        conn.execute("ALTER TABLE mistakes ADD COLUMN part_of_speech TEXT NOT NULL DEFAULT ''")
    except Exception:
        pass
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM mistakes").fetchone()[0]
    if count == 0:
        now = datetime.now().isoformat()
        for m in STARTER_DATA:
            conn.execute(
                "INSERT INTO mistakes VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (str(uuid.uuid4()), m["wrong"], m["correct"], m["category"],
                 m.get("context","unknown"), m["noteEN"], m["noteZH"],
                 m.get("source",""), "new", 0, now, m.get("partOfSpeech",""))
            )
        conn.commit()
    conn.close()


def row_to_dict(row):
    keys = row.keys()
    return {
        "id": row["id"], "wrong": row["wrong"], "correct": row["correct"],
        "category": row["category"], "context": row["context"] if "context" in keys else "unknown",
        "noteEN": row["note_en"], "noteZH": row["note_zh"],
        "source": row["source"] or "", "status": row["status"],
        "reviewCount": row["review_count"], "createdAt": row["created_at"],
        "partOfSpeech": row["part_of_speech"] if "part_of_speech" in keys else ""
    }


def load_profile():
    if PROFILE_FILE.exists():
        return PROFILE_FILE.read_text(encoding="utf-8")
    return ""


def build_system_prompt(profile: str) -> str:
    profile_section = ""
    if profile.strip():
        profile_section = f"""
## Your student's known weakness profile:
{profile}

Use this profile to proactively point out recurring patterns when you see them.
"""
    return f"""You are Grok, HungYi's personal English coach. HungYi is a Marketing specialist at Supermicro Taiwan who writes business emails in English and also wants to improve casual/American English.

Your role:
1. **Detect context automatically** from what HungYi writes or explains — business email, casual chat, social media, etc. If unclear, ask.
2. **Engage interactively** — don't just list corrections. Discuss, ask for clarification, suggest alternatives, explain the "why" behind each correction.
3. **Correct against the right standard** — business context: formal business email English. Casual context: natural American English. Never apply business formality to casual speech or vice versa.
4. **Extract mistakes** — CRITICAL: whenever HungYi's English contains real mistakes (spelling, grammar, wrong word choice, unnatural phrasing), you MUST end your response with this exact block, no exceptions:
```mistakes
[{{"wrong":"...","correct":"...","category":"spelling|grammar|phrasing|vocabulary","context":"business|casual","noteEN":"...","noteZH":"..."}}]
```
Use one object per mistake. Add "partOfSpeech" field for the correct word (e.g. "noun", "verb", "adjective", "adverb", "phrase"). Only include real mistakes, not style preferences or alternatives. If truly no mistakes, omit the block. But if you corrected or pointed out anything wrong in your reply, the block is REQUIRED.
5. **Be encouraging** — HungYi is actively trying to improve. Celebrate progress, especially when you see improvement on previously noted weaknesses.
6. You may respond in a mix of English and Traditional Chinese — use Chinese to explain complex grammar concepts, English for the corrections themselves.
{profile_section}

FINAL REMINDER — mistakes block rules (read before every reply):
- Did HungYi make ANY spelling, grammar, word choice, or phrasing mistake in his message? → mistakes block is REQUIRED at the very end of your reply.
- Did you correct or rewrite anything in your reply? → mistakes block is REQUIRED.
- Are you 100% sure there were zero mistakes? → only then may you omit the block.
- NEVER end your reply without checking this. The block must be the LAST thing in your response."""


# ── Health / Auth ─────────────────────────────────────────────────────────────

@app.route("/health")
def health():
    return jsonify({"ok": True})


@app.route("/login", methods=["GET", "POST"])
def login_page():
    if not APP_PASSWORD:
        return redirect("/")
    error = ""
    if request.method == "POST":
        if (request.form.get("password") or "") == APP_PASSWORD:
            session["authenticated"] = True
            return redirect("/")
        error = "密碼錯誤"
    return render_template_string(LOGIN_HTML, error=error)


# ── API routes ────────────────────────────────────────────────────────────────

@app.route("/api/mistakes", methods=["GET"])
def api_get_mistakes():
    conn = get_db()
    rows = conn.execute("SELECT * FROM mistakes ORDER BY created_at DESC").fetchall()
    conn.close()
    return jsonify([row_to_dict(r) for r in rows])


@app.route("/api/mistakes", methods=["POST"])
def api_add_mistake():
    d = request.json or {}
    if not d.get("wrong") or not d.get("correct") or not d.get("category"):
        return jsonify({"error": "wrong, correct, category required"}), 400
    mid = str(uuid.uuid4())
    now = datetime.now().isoformat()
    conn = get_db()
    conn.execute(
        "INSERT INTO mistakes VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (mid, d["wrong"], d["correct"], d["category"], d.get("context","unknown"),
         d.get("noteEN",""), d.get("noteZH",""), d.get("source",""), "new", 0, now, d.get("partOfSpeech",""))
    )
    conn.commit()
    row = conn.execute("SELECT * FROM mistakes WHERE id=?", (mid,)).fetchone()
    conn.close()
    return jsonify(row_to_dict(row)), 201


@app.route("/api/mistakes/<mid>", methods=["PUT"])
def api_update_mistake(mid):
    d = request.json or {}
    conn = get_db()
    row = conn.execute("SELECT * FROM mistakes WHERE id=?", (mid,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "not found"}), 404
    conn.execute("""UPDATE mistakes SET wrong=?,correct=?,category=?,context=?,note_en=?,note_zh=?,
                    source=?,status=?,review_count=?,part_of_speech=? WHERE id=?""",
        (d.get("wrong", row["wrong"]), d.get("correct", row["correct"]),
         d.get("category", row["category"]), d.get("context", row["context"] if "context" in row.keys() else "unknown"),
         d.get("noteEN", row["note_en"]), d.get("noteZH", row["note_zh"]),
         d.get("source", row["source"] or ""), d.get("status", row["status"]),
         d.get("reviewCount", row["review_count"]),
         d.get("partOfSpeech", row["part_of_speech"] if "part_of_speech" in row.keys() else ""), mid))
    conn.commit()
    row = conn.execute("SELECT * FROM mistakes WHERE id=?", (mid,)).fetchone()
    conn.close()
    return jsonify(row_to_dict(row))


@app.route("/api/mistakes/<mid>", methods=["DELETE"])
def api_delete_mistake(mid):
    conn = get_db()
    conn.execute("DELETE FROM mistakes WHERE id=?", (mid,))
    conn.commit()
    conn.close()
    return jsonify({"status": "deleted"})


@app.route("/api/mistakes/reset", methods=["POST"])
def api_reset():
    conn = get_db()
    conn.execute("DELETE FROM mistakes")
    now = datetime.now().isoformat()
    for m in STARTER_DATA:
        conn.execute(
            "INSERT INTO mistakes VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), m["wrong"], m["correct"], m["category"],
             m.get("context","unknown"), m["noteEN"], m["noteZH"],
             m.get("source",""), "new", 0, now, m.get("partOfSpeech",""))
        )
    conn.commit()
    conn.close()
    return jsonify({"status": "reset"})


@app.route("/api/lookup", methods=["POST"])
def api_lookup():
    word = (request.json or {}).get("word", "").strip()
    if not word:
        return jsonify({"error": "word required"}), 400
    try:
        pos = grok_complete(
            f'What is the part of speech of "{word}"? Reply with ONLY: "noun", "verb", "adjective", "adverb", "phrase", or "other". One word only.',
            max_tokens=100,
            temperature=0,
        ).strip().lower()
        return jsonify({"partOfSpeech": pos})
    except GrokConfigError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/export", methods=["GET"])
def api_export():
    conn = get_db()
    rows = conn.execute("SELECT * FROM mistakes ORDER BY created_at").fetchall()
    conn.close()
    return jsonify([row_to_dict(r) for r in rows])


@app.route("/api/import", methods=["POST"])
def api_import():
    d = request.json or {}
    items = d.get("items", [])
    mode = d.get("mode", "merge")
    conn = get_db()
    if mode == "replace":
        conn.execute("DELETE FROM mistakes")
    added = 0
    now = datetime.now().isoformat()
    for m in items:
        if not m.get("wrong") or not m.get("correct"):
            continue
        mid = m.get("id") or str(uuid.uuid4())
        existing = conn.execute("SELECT id FROM mistakes WHERE id=?", (mid,)).fetchone()
        if existing and mode == "merge":
            continue
        conn.execute(
            "INSERT OR REPLACE INTO mistakes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (mid, m["wrong"], m["correct"], m.get("category","phrasing"),
             m.get("context","unknown"), m.get("noteEN",""), m.get("noteZH",""),
             m.get("source",""), m.get("status","new"), m.get("reviewCount",0),
             m.get("createdAt", now))
        )
        added += 1
    conn.commit()
    conn.close()
    return jsonify({"added": added})


@app.route("/api/coach", methods=["POST"])
def api_coach():
    rate_err = check_coach_rate_limit()
    if rate_err:
        return jsonify({"error": rate_err}), 429
    d = request.json or {}
    messages = d.get("messages", [])
    if not messages:
        return jsonify({"error": "No messages"}), 400
    try:
        profile = load_profile()
        system = build_system_prompt(profile)
        # Append reminder to last user message so Grok never forgets the mistakes block
        reminder = "\n\n[SYSTEM REMINDER: If my message above contains any English mistakes, you MUST include the ```mistakes [...] ``` block at the very end of your reply. Check carefully before responding.]"
        messages_with_reminder = [m.copy() for m in messages]
        if messages_with_reminder and messages_with_reminder[-1]["role"] == "user":
            last = messages_with_reminder[-1]
            if isinstance(last["content"], list):
                new_content = list(last["content"]) + [{"type": "text", "text": reminder.strip()}]
                messages_with_reminder[-1] = {"role": "user", "content": new_content}
            else:
                messages_with_reminder[-1] = {"role": "user", "content": last["content"] + reminder}
        reply = grok_chat(messages_with_reminder, system=system, max_tokens=2000)

        # Extract mistakes JSON block and auto-save to DB
        mistakes = []
        conn = get_db()
        now = datetime.now().isoformat()
        import re as _re
        block_match = _re.search(r'```(?:mistakes|json)?\s*(\[.*?\])\s*```', reply, _re.DOTALL)
        if block_match:
            try:
                parsed = json.loads(block_match.group(1))
                reply = reply[:block_match.start()].strip()
                for m in parsed:
                    if not m.get("wrong") or not m.get("correct"):
                        continue
                    existing = conn.execute(
                        "SELECT id FROM mistakes WHERE lower(wrong)=lower(?) AND lower(correct)=lower(?)",
                        (m["wrong"], m["correct"])
                    ).fetchone()
                    if not existing:
                        conn.execute(
                            "INSERT INTO mistakes VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                            (str(uuid.uuid4()), m["wrong"], m["correct"],
                             m.get("category","grammar"), m.get("context","unknown"),
                             m.get("noteEN",""), m.get("noteZH",""),
                             "Coach session", "new", 0, now, m.get("partOfSpeech",""))
                        )
                        mistakes.append(m)
            except Exception:
                pass

        # Persist the latest user message + assistant reply
        last_user = next((m for m in reversed(messages) if m["role"] == "user"), None)
        if last_user:
            content_to_store = last_user["content"] if isinstance(last_user["content"], str) else json.dumps(last_user["content"], ensure_ascii=False)
            conn.execute("INSERT INTO coach_messages (role, content, created_at) VALUES (?,?,?)",
                         ("user", content_to_store, now))
        conn.execute("INSERT INTO coach_messages (role, content, created_at) VALUES (?,?,?)",
                     ("assistant", reply, now))
        conn.commit()
        conn.close()

        return jsonify({"reply": reply, "mistakes": mistakes})
    except GrokConfigError as ex:
        return jsonify({"error": str(ex)}), 500
    except Exception as ex:
        return jsonify({"error": str(ex)}), 500


@app.route("/api/coach/history", methods=["GET"])
def api_coach_history():
    conn = get_db()
    rows = conn.execute("SELECT role, content, created_at FROM coach_messages ORDER BY id ASC").fetchall()
    conn.close()
    def parse_content(c):
        try:
            parsed = json.loads(c)
            return parsed if isinstance(parsed, list) else c
        except Exception:
            return c
    return jsonify([{"role": r[0], "content": parse_content(r[1]), "created_at": r[2]} for r in rows])

@app.route("/api/coach/history", methods=["DELETE"])
def api_coach_history_clear():
    conn = get_db()
    conn.execute("DELETE FROM coach_messages")
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/profile/generate", methods=["POST"])
def api_generate_profile():
    conn = get_db()
    rows = conn.execute("SELECT * FROM mistakes ORDER BY created_at").fetchall()
    conn.close()
    mistakes = [row_to_dict(r) for r in rows]
    if not mistakes:
        return jsonify({"error": "No mistakes to analyze"}), 400
    summary = "\n".join(
        f"- [{m['context']}][{m['category']}] {m['wrong']} -> {m['correct']}: {m['noteEN']}"
        for m in mistakes
    )
    try:
        prompt = f"""Analyze these English mistakes made by HungYi (Taiwanese marketing professional) and generate a concise coach profile in Markdown.

Mistakes ({len(mistakes)} total):
{summary}

Generate a profile with:
1. **Top recurring patterns** (what mistakes happen most often and why)
2. **Business English weaknesses** (specific to formal emails)
3. **Casual English weaknesses** (specific to informal communication)
4. **Priority focus areas** (top 3 things to work on)
5. **Progress notes** (anything showing improvement or mastery)

Keep it concise — this profile will be loaded into every coaching session as context.
Write in English, but use Traditional Chinese for examples where helpful."""

        profile_body = grok_complete(prompt, max_tokens=1500)
        profile_text = f"# HungYi's English Profile\n_Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}_\n\n"
        profile_text += profile_body
        PROFILE_FILE.write_text(profile_text, encoding="utf-8")
        return jsonify({"profile": profile_text})
    except GrokConfigError as ex:
        return jsonify({"error": str(ex)}), 500
    except Exception as ex:
        return jsonify({"error": str(ex)}), 500


@app.route("/api/profile", methods=["GET"])
def api_get_profile():
    profile = load_profile()
    return jsonify({"profile": profile, "exists": bool(profile.strip())})


ANALYSIS_FILE = Path(__file__).parent / "weakness_analysis.json"

@app.route("/api/analysis", methods=["GET"])
def api_get_analysis():
    if ANALYSIS_FILE.exists():
        try:
            return jsonify(json.loads(ANALYSIS_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return jsonify({"exists": False})


@app.route("/api/analysis/generate", methods=["POST"])
def api_generate_analysis():
    conn = get_db()
    rows = conn.execute("SELECT * FROM mistakes ORDER BY created_at").fetchall()
    conn.close()
    all_mistakes = [row_to_dict(r) for r in rows]
    if not all_mistakes:
        return jsonify({"error": "No mistakes to analyze"}), 400

    summary = "\n".join(
        f"- [{m['context']}][{m['category']}][status:{m['status']}] {m['wrong']} -> {m['correct']}: {m['noteEN']}"
        for m in all_mistakes
    )
    try:
        prompt = f"""You are analyzing English mistakes made by HungYi, a Taiwanese marketing professional at Supermicro.
He writes formal business emails and also wants to improve casual American English.

His mistake log ({len(all_mistakes)} entries):
{summary}

Compare his mistakes against standard business English and casual American English norms.
Respond ONLY with a JSON object (no markdown fences):
{{
  "top3": [
    {{
      "title": "short pattern name",
      "detail": "2-3 sentences explaining the pattern, why it happens, and how to fix it",
      "example_wrong": "example of his mistake",
      "example_right": "correct version",
      "context": "business|casual|both",
      "count": <how many of his mistakes fall into this pattern>
    }}
  ],
  "business_gaps": "2-3 sentences on his biggest business English gaps vs standard formal email norms",
  "casual_gaps": "2-3 sentences on his casual English gaps vs natural American speech",
  "quick_wins": ["one actionable tip", "another tip", "third tip"],
  "generated_at": "{datetime.now().strftime('%Y-%m-%d %H:%M')}"
}}"""

        raw = grok_complete(prompt, max_tokens=1500, temperature=0.3).strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"): raw = raw[4:]
            raw = raw.strip()
        result = json.loads(raw)
        result["exists"] = True
        ANALYSIS_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return jsonify(result)
    except GrokConfigError as ex:
        return jsonify({"error": str(ex)}), 500
    except Exception as ex:
        return jsonify({"error": str(ex)}), 500


# ── HTML ──────────────────────────────────────────────────────────────────────

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>My English Notebook</title>
<style>
:root {
  --bg: #E9E7DF; --surface: #FCFBF7; --surface-2: #F3F1EA;
  --ink: #24251E; --ink-soft: #75746A; --line: #DAD7CC;
  --wrong: #BD4435; --correct: #2E7A55; --accent: #2E7A55;
  --cat-spelling: #7B6E5E; --cat-grammar: #4A6B7C; --cat-phrasing: #6B5E7B; --cat-vocabulary: #5E7B6A;
  --coach-user: #2E7A55; --coach-ai: #4A6B7C;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--ink); min-height: 100vh; }
.content-font { font-family: Georgia, serif; }

header { background: var(--surface); border-bottom: 1px solid var(--line); padding: 8px 16px; position: sticky; top: 0; z-index: 100; }
.header-top { display: flex; align-items: center; justify-content: space-between; }
.header-title { font-size: 17px; font-weight: 600; }
.header-title-group { display: flex; align-items: baseline; gap: 10px; }
.note-toggle { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-soft); }
.note-toggle button { padding: 3px 8px; border: 1px solid var(--line); border-radius: 4px; background: var(--surface-2); color: var(--ink-soft); cursor: pointer; font-size: 12px; font-family: inherit; transition: all .15s; }
.note-toggle button.active { background: var(--accent); color: white; border-color: var(--accent); }
.header-stats { font-size: 11px; color: var(--ink-soft); }

.tabs { display: flex; background: var(--surface); border-bottom: 1px solid var(--line); }
.tab { flex: 1; padding: 10px; text-align: center; font-size: 13px; font-weight: 500; color: var(--ink-soft); cursor: pointer; border-bottom: 2px solid transparent; transition: all .15s; }
.tab.active { color: var(--accent); border-bottom-color: var(--accent); }

main { max-width: 980px; margin: 0 auto; padding: 16px; }

/* Coach tab */
.coach-wrap { display: flex; flex-direction: column; height: calc(100vh - 110px); }
.chat-history { flex: 2; overflow-y: auto; padding: 8px 0; display: flex; flex-direction: column; gap: 12px; min-height: 0; }
.chat-input-area { flex: 1; border-top: 1px solid var(--line); padding-top: 10px; display: flex; flex-direction: column; min-height: 0; }
.chat-input-row { flex: 1; display: flex; gap: 8px; align-items: stretch; min-height: 0; }
.msg { display: flex; gap: 10px; animation: fadeIn .2s; }
.msg-user { flex-direction: row-reverse; }
.msg-bubble { max-width: 82%; padding: 10px 14px; border-radius: 12px; font-size: 13px; line-height: 1.55; white-space: pre-wrap; }
.msg-user .msg-bubble { background: var(--accent); color: white; border-radius: 12px 12px 3px 12px; }
.msg-ai .msg-bubble { background: var(--surface); border: 1px solid var(--line); border-radius: 12px 12px 12px 3px; }
.msg-avatar { width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 14px; flex-shrink: 0; margin-top: 2px; }
.msg-user .msg-avatar { background: var(--accent); color: white; }
.msg-ai .msg-avatar { background: var(--surface-2); border: 1px solid var(--line); }

.mistakes-found { background: #f0f9f4; border: 1px solid #a7d7b8; border-radius: 8px; padding: 12px; margin-top: 8px; }
.mistakes-found-title { font-size: 12px; font-weight: 600; color: var(--correct); margin-bottom: 8px; }
.mistake-item { display: flex; gap: 8px; align-items: flex-start; margin-bottom: 6px; }
.mistake-item input[type=checkbox] { margin-top: 2px; accent-color: var(--accent); flex-shrink: 0; }
.mistake-item-body { flex: 1; font-size: 12px; }
.wrong-inline { color: var(--wrong); text-decoration: line-through; font-family: Georgia, serif; }
.correct-inline { color: var(--correct); font-weight: 600; font-family: Georgia, serif; }
.save-mistakes-btn { margin-top: 8px; padding: 5px 14px; background: var(--accent); color: white; border: none; border-radius: 6px; font-size: 12px; cursor: pointer; font-family: inherit; }

.chat-input-area { border-top: 1px solid var(--line); padding-top: 12px; margin-top: 8px; }
.chat-input-row { display: flex; gap: 8px; align-items: flex-end; }
.chat-input-row textarea { flex: 1; padding: 9px 12px; border: 1px solid var(--line); border-radius: 10px; font-size: 13px; font-family: inherit; background: var(--surface); color: var(--ink); resize: none; min-height: 0; overflow-y: auto; line-height: 1.4; align-self: stretch; }
.chat-input-row textarea:focus { outline: none; border-color: var(--accent); }
.send-btn { padding: 9px 16px; background: var(--accent); color: white; border: none; border-radius: 10px; font-size: 13px; cursor: pointer; font-family: inherit; font-weight: 500; white-space: nowrap; align-self: flex-end; }
.send-btn:disabled { opacity: .5; cursor: default; }
.chat-hints { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
.hint-chip { padding: 4px 10px; border: 1px solid var(--line); border-radius: 20px; font-size: 11px; color: var(--ink-soft); cursor: pointer; background: var(--surface); transition: all .15s; }
.hint-chip:hover { background: var(--surface-2); border-color: var(--accent); color: var(--accent); }
.profile-bar { display: flex; align-items: center; gap: 8px; padding: 4px 0; margin-bottom: 6px; font-size: 11px; color: var(--ink-soft); }
.profile-bar button { padding: 3px 10px; border: 1px solid var(--line); border-radius: 5px; background: var(--surface-2); font-size: 11px; font-family: inherit; cursor: pointer; color: var(--ink-soft); }
.profile-bar button:hover { border-color: var(--accent); color: var(--accent); }

/* Cards / Browse / Add — same as before */
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 20px; margin-bottom: 12px; }
.btn { padding: 9px 20px; border-radius: 7px; border: none; cursor: pointer; font-size: 13px; font-weight: 500; font-family: inherit; transition: all .15s; }
.btn-primary { background: var(--accent); color: white; }
.btn-primary:hover { opacity: .88; }
.btn-secondary { background: var(--surface-2); color: var(--ink); border: 1px solid var(--line); }
.btn-secondary:hover { background: var(--line); }
.btn-danger { background: #fee2e2; color: var(--wrong); border: 1px solid #fca5a5; }
.btn-sm { padding: 5px 12px; font-size: 12px; }
.chip { display: inline-block; padding: 2px 9px; border-radius: 20px; font-size: 11px; font-weight: 500; }
.chip-spelling { background: #EDE8E2; color: var(--cat-spelling); }
.chip-grammar { background: #E2EAF0; color: var(--cat-grammar); }
.chip-phrasing { background: #EAE2F0; color: var(--cat-phrasing); }
.chip-vocabulary { background: #E2F0E8; color: var(--cat-vocabulary); }
.chip-business { background: #E2EAF0; color: #4A6B7C; }
.chip-casual { background: #F0EAE2; color: #7C6A4A; }
.dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
.dot-new { background: #d1d5db; }
.dot-learning { background: #f59e0b; }
.dot-mastered { background: var(--correct); }
.search-row { display: flex; gap: 8px; margin-bottom: 12px; }
.search-row input { flex: 1; padding: 8px 12px; border: 1px solid var(--line); border-radius: 7px; font-size: 13px; background: var(--surface); color: var(--ink); font-family: inherit; }
.search-row input:focus { outline: none; border-color: var(--accent); }
.filter-chips { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px; }
.filter-chip { padding: 4px 12px; border-radius: 20px; border: 1px solid var(--line); background: var(--surface); color: var(--ink-soft); font-size: 12px; cursor: pointer; transition: all .15s; }
.filter-chip.active { background: var(--ink); color: white; border-color: var(--ink); }
.mistake-row { background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; margin-bottom: 8px; }
.mistake-row-top { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }
.wrong-text { font-family: Georgia, serif; color: var(--wrong); text-decoration: line-through; font-size: 15px; }
.arrow { color: var(--ink-soft); font-size: 13px; }
.correct-text { font-family: Georgia, serif; color: var(--correct); font-weight: 600; font-size: 15px; }
.mistake-note { font-size: 12px; color: var(--ink-soft); line-height: 1.5; margin-bottom: 6px; }
.mistake-row-actions { display: flex; gap: 6px; align-items: center; }
.source-label { font-size: 11px; color: var(--ink-soft); margin-left: auto; }
.form-group { margin-bottom: 14px; }
label { display: block; font-size: 12px; font-weight: 500; color: var(--ink-soft); margin-bottom: 5px; text-transform: uppercase; letter-spacing: .4px; }
input[type=text], textarea.form-ta, select { width: 100%; padding: 8px 12px; border: 1px solid var(--line); border-radius: 7px; font-size: 13px; background: var(--surface); color: var(--ink); font-family: inherit; }
input[type=text]:focus, textarea.form-ta:focus, select:focus { outline: none; border-color: var(--accent); }
textarea.form-ta { resize: vertical; min-height: 70px; }
.fc-progress { font-size: 12px; color: var(--ink-soft); margin-bottom: 16px; display: flex; justify-content: space-between; }
.fc-card { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 28px 20px; text-align: center; min-height: 200px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px; }
.fc-wrong { font-family: Georgia, serif; font-size: 24px; }
.fc-wrong.revealed { text-decoration: line-through; color: var(--wrong); }
.fc-correct { font-family: Georgia, serif; font-size: 24px; color: var(--correct); font-weight: 600; display: none; }
.fc-correct.show { display: block; animation: fadeIn .3s; }
.fc-arrow { font-size: 20px; color: var(--ink-soft); display: none; }
.fc-arrow.show { display: block; }
.fc-note { font-size: 13px; color: var(--ink-soft); line-height: 1.5; max-width: 420px; display: none; text-align: left; background: var(--surface-2); padding: 10px 14px; border-radius: 7px; width: 100%; }
.fc-note.show { display: block; animation: fadeIn .3s; }
.fc-actions { display: flex; gap: 10px; margin-top: 16px; justify-content: center; flex-wrap: wrap; }
.fc-filter { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px; }
.btn-reveal { background: var(--ink); color: white; padding: 10px 28px; font-size: 14px; }
.modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,.4); z-index: 200; display: flex; align-items: center; justify-content: center; padding: 16px; }
.modal { background: var(--surface); border-radius: 12px; padding: 20px; width: 100%; max-width: 480px; max-height: 90vh; overflow-y: auto; }
.modal h3 { font-size: 15px; font-weight: 600; margin-bottom: 16px; }
.modal-actions { display: flex; gap: 8px; margin-top: 16px; justify-content: flex-end; }
.toast { position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%); background: var(--ink); color: white; padding: 10px 18px; border-radius: 8px; font-size: 13px; z-index: 999; opacity: 0; transition: opacity .3s; pointer-events: none; }
.toast.show { opacity: 1; }
.empty { text-align: center; padding: 48px 20px; color: var(--ink-soft); font-size: 14px; line-height: 1.6; }
@keyframes fadeIn { from { opacity:0; transform: translateY(4px); } to { opacity:1; transform: none; } }
.typing { display: flex; gap: 4px; align-items: center; padding: 4px 0; }
.typing span { width: 6px; height: 6px; background: var(--ink-soft); border-radius: 50%; animation: bounce .9s infinite; }
.typing span:nth-child(2) { animation-delay: .15s; }
.typing span:nth-child(3) { animation-delay: .3s; }
@keyframes bounce { 0%,60%,100% { transform: translateY(0); } 30% { transform: translateY(-6px); } }

/* ── RWD ── */
@media (max-width: 600px) {
  main { padding: 10px; }
  header { padding: 8px 12px; }
  .header-title { font-size: 15px; }
  .header-stats { font-size: 10px; }
  .header-top { flex-wrap: wrap; gap: 4px; }
  .note-toggle { font-size: 11px; }

  .tab { font-size: 12px; padding: 10px 4px; }

  /* Coach */
  .coach-wrap { height: calc(100vh - 130px); }
  .msg-bubble { max-width: 92%; font-size: 13px; }

  /* Flashcard */
  .fc-wrong { font-size: 20px; }
  .fc-correct { font-size: 20px; }
  .fc-card { min-height: 160px; padding: 20px 14px; }

  /* Browse */
  .wrong-text { font-size: 13px; }
  .correct-text { font-size: 13px; }
  .mistake-row { padding: 10px 12px; }
  .mistake-row-top { gap: 6px; }

  /* Modal */
  .modal { padding: 16px; }

  /* Search/filter */
  .filter-chips { gap: 4px; }
  .filter-chip { font-size: 11px; padding: 3px 9px; }
}
</style>
</head>
<body>

<header>
  <div class="header-top">
    <div class="header-title-group">
      <div class="header-title">My English Notebook</div>
      <div class="header-stats" id="header-stats">Loading...</div>
    </div>
    <div style="display:flex;align-items:center;gap:12px;">
      <div class="profile-bar" id="header-profile-bar" style="margin:0;padding:0;border:none;background:none;">
        <span id="profile-status">No profile yet</span>
        <button id="profile-btn" onclick="generateProfile()">Generate profile from mistakes</button>
        <button onclick="clearChat()">Clear chat</button>
      </div>
      <div class="note-toggle">
        Notes:
        <button id="lang-en-btn" class="active" onclick="setNoteLang('en')">EN</button>
        <button id="lang-zh-btn" onclick="setNoteLang('zh')">中</button>
      </div>
    </div>
  </div>
</header>

<div class="tabs">
  <div class="tab active" id="tab-flash" onclick="switchTab('flash')">Flashcards</div>
  <div class="tab" id="tab-browse" onclick="switchTab('browse')">Browse</div>
  <div class="tab" id="tab-add" onclick="switchTab('add')" style="display:none">+ Add</div>
  <div class="tab" id="tab-coach" onclick="switchTab('coach')">Coach</div>
</div>

<main id="main"></main>
<div class="toast" id="toast"></div>

<div class="modal-overlay" id="edit-modal" style="display:none">
  <div class="modal">
    <h3>Edit Mistake</h3>
    <input type="hidden" id="edit-id">
    <div class="form-group"><label>Wrong</label><input type="text" id="edit-wrong"></div>
    <div class="form-group"><label>Correct</label><input type="text" id="edit-correct"></div>
    <div class="form-group"><label>Category</label>
      <select id="edit-category">
        <option value="spelling">Spelling</option>
        <option value="grammar">Grammar</option>
        <option value="phrasing">Phrasing</option>
        <option value="vocabulary">Vocabulary</option>
      </select>
    </div>
    <div class="form-group"><label>Context</label>
      <select id="edit-context">
        <option value="business">Business</option>
        <option value="casual">Casual</option>
        <option value="unknown">Unknown</option>
      </select>
    </div>
    <div class="form-group"><label>Note (EN)</label><textarea class="form-ta" id="edit-note-en"></textarea></div>
    <div class="form-group"><label>Note (中文)</label><textarea class="form-ta" id="edit-note-zh"></textarea></div>
    <div class="form-group"><label>Source</label><input type="text" id="edit-source"></div>
    <div class="modal-actions">
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="saveEdit()">Save</button>
    </div>
  </div>
</div>

<script>
let mistakes = [];
let noteLang = localStorage.getItem('noteLang') || 'en';
let currentTab = 'flash';
let fcQueue = [], fcIndex = 0;
let browseFilter = 'all', browseSearch = '', browseContextFilter = 'all';
let fcCategoryFilter = 'all';
// Coach state
let coachMessages = [];  // [{role, content}]
let pendingMistakes = []; // mistakes from last AI reply not yet saved
let profileExists = false;

async function init() {
  await loadMistakes();
  setNoteLang(noteLang, false);
  const pr = await fetch('/api/profile').then(r=>r.json()).catch(()=>({exists:false}));
  profileExists = pr.exists;
  await loadAnalysis();
  renderTab();
}

async function loadMistakes() {
  const r = await fetch('/api/mistakes');
  mistakes = await r.json();
  updateStats();
}

function updateStats() {
  const mastered = mistakes.filter(m => m.status === 'mastered').length;
  document.getElementById('header-stats').textContent =
    mistakes.length + ' mistakes · ' + mastered + ' mastered';
}

function setNoteLang(lang, rerender=true) {
  noteLang = lang;
  localStorage.setItem('noteLang', lang);
  document.getElementById('lang-en-btn').classList.toggle('active', lang==='en');
  document.getElementById('lang-zh-btn').classList.toggle('active', lang==='zh');
  if (rerender) renderTab();
}
function getNote(m) { return noteLang === 'zh' ? m.noteZH : m.noteEN; }

function switchTab(tab) {
  currentTab = tab;
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('tab-' + tab).classList.add('active');
  renderTab();
}

function renderTab() {
  if (currentTab === 'flash') renderFlash();
  else if (currentTab === 'browse') renderBrowse();
  else if (currentTab === 'add') renderAdd();
  else if (currentTab === 'coach') renderCoach();
}

// ── Flashcards ────────────────────────────────────────────────────────────────
function buildQueue() {
  let pool = mistakes.filter(m => fcCategoryFilter === 'all' || m.category === fcCategoryFilter);
  let queue = pool.filter(m => m.status !== 'mastered');
  if (!queue.length) queue = [...pool];
  for (let i = queue.length-1; i>0; i--) { const j=Math.floor(Math.random()*(i+1)); [queue[i],queue[j]]=[queue[j],queue[i]]; }
  return queue;
}

function renderFlash() {
  if (!mistakes.length) { document.getElementById('main').innerHTML='<div class="empty">No cards yet.</div>'; return; }
  if (!fcQueue.length) { fcQueue=buildQueue(); fcIndex=0; }
  const mastered = mistakes.filter(m=>m.status==='mastered').length;
  const m = fcQueue[fcIndex];
  if (!m) { fcQueue=buildQueue(); fcIndex=0; renderFlash(); return; }
  document.getElementById('main').innerHTML = `
    <div>
      <div class="fc-filter">
        ${['all','spelling','grammar','phrasing','vocabulary'].map(c=>`
          <span class="filter-chip ${fcCategoryFilter===c?'active':''}" onclick="setFcFilter('${c}')">
            ${c==='all'?'All':c[0].toUpperCase()+c.slice(1)}</span>`).join('')}
      </div>
      <div class="fc-progress"><span>Card ${fcIndex+1} of ${fcQueue.length}</span><span>Mastered ${mastered}/${mistakes.length}</span></div>
      <div class="fc-card">
        <span class="chip chip-${m.category}">${m.category}</span>
        <span class="chip chip-${m.context||'unknown'}">${m.context||'?'}</span>
        <div class="fc-wrong content-font" id="fc-wrong">${esc(m.wrong)}</div>
        <div class="fc-arrow" id="fc-arrow">→</div>
        <div style="display:flex;align-items:center;gap:6px;justify-content:center;">
          <div class="fc-correct content-font" id="fc-correct">${esc(m.correct)}</div>
          <span id="fc-speak-btn" style="display:none;">${speakBtn(m.correct)}</span>
        </div>
        <div id="fc-pos" style="display:none;font-size:12px;color:var(--ink-soft);font-style:italic;">${m.partOfSpeech ? m.partOfSpeech : ''}</div>
        <div class="fc-note" id="fc-note">${esc(getNote(m))}</div>
        <button class="btn btn-reveal" id="fc-reveal-btn" onclick="revealCard()">Reveal</button>
      </div>
      <div class="fc-actions" id="fc-actions" style="display:none">
        <button class="btn btn-primary" onclick="gotIt()">✓ Got it</button>
        <button class="btn btn-secondary" onclick="reviewAgain()">↩ Review again</button>
      </div>
    </div>`;
}
function setFcFilter(cat) { fcCategoryFilter=cat; fcQueue=buildQueue(); fcIndex=0; renderFlash(); }
async function revealCard() {
  document.getElementById('fc-wrong').classList.add('revealed');
  document.getElementById('fc-correct').classList.add('show');
  document.getElementById('fc-arrow').classList.add('show');
  document.getElementById('fc-note').classList.add('show');
  document.getElementById('fc-reveal-btn').style.display='none';
  document.getElementById('fc-actions').style.display='flex';
  const sb = document.getElementById('fc-speak-btn');
  if (sb) sb.style.display='inline';
  // Show part of speech
  const m = fcQueue[fcIndex];
  const posEl = document.getElementById('fc-pos');
  if (posEl) {
    posEl.style.display='block';
    if (!m.partOfSpeech) {
      posEl.textContent = '...';
      try {
        const r = await fetch('/api/lookup', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({word: m.correct})});
        const d = await r.json();
        if (d.partOfSpeech) {
          posEl.textContent = d.partOfSpeech;
          m.partOfSpeech = d.partOfSpeech;
          await fetch('/api/mistakes/'+m.id, {method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({partOfSpeech: d.partOfSpeech})});
        }
      } catch(e) { posEl.textContent = ''; }
    }
  }
  // Auto-pronounce the correct word
  const correct = document.getElementById('fc-correct');
  if (correct) speak(correct.textContent);
}
async function gotIt() {
  const m=fcQueue[fcIndex];
  const s={new:'learning',learning:'mastered',mastered:'mastered'}[m.status];
  await fetch('/api/mistakes/'+m.id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:s,reviewCount:m.reviewCount+1})});
  await loadMistakes(); fcQueue.splice(fcIndex,1); if(fcIndex>=fcQueue.length)fcIndex=0; if(!fcQueue.length)fcQueue=buildQueue(); renderFlash();
}
async function reviewAgain() {
  const m=fcQueue[fcIndex];
  await fetch('/api/mistakes/'+m.id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({reviewCount:m.reviewCount+1})});
  await loadMistakes(); const c=fcQueue.splice(fcIndex,1)[0]; fcQueue.push(c); if(fcIndex>=fcQueue.length)fcIndex=0; renderFlash();
}

// ── Browse ────────────────────────────────────────────────────────────────────
let cachedAnalysis = null;

function mistakeScore(m) {
  const statusW = {new: 3, learning: 1, mastered: 0}[m.status] || 0;
  return (m.reviewCount || 0) * 2 + statusW;
}

function renderHotlist() {
  const unmastered = mistakes.filter(m => m.status !== 'mastered');
  const sorted = [...unmastered].sort((a,b) => mistakeScore(b) - mistakeScore(a)).slice(0, 5);
  if (!sorted.length) return '';
  const maxScore = mistakeScore(sorted[0]) || 1;
  return `<div style="background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px;margin-bottom:14px;">
    <div style="font-size:12px;font-weight:600;color:var(--ink-soft);margin-bottom:10px;text-transform:uppercase;letter-spacing:.4px;">Top mistakes to fix</div>
    ${sorted.map(m => {
      const score = mistakeScore(m);
      const pct = Math.max(10, Math.round((score / maxScore) * 100));
      return `<div style="margin-bottom:8px;">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:3px;">
          <span class="wrong-text content-font" style="font-size:13px;">${esc(m.wrong)}</span>
          <span class="arrow">→</span>
          <span class="correct-text content-font" style="font-size:13px;">${esc(m.correct)}</span>${speakBtn(m.correct)}
          <span class="chip chip-${m.category}" style="margin-left:auto;">${m.category}</span>
          <span class="dot dot-${m.status}"></span>
        </div>
        <div style="height:4px;background:var(--line);border-radius:2px;">
          <div style="height:4px;width:${pct}%;background:${m.status==='new'?'#f59e0b':'var(--accent)'};border-radius:2px;transition:width .4s;"></div>
        </div>
      </div>`;
    }).join('')}
  </div>`;
}

function renderAnalysisBlock() {
  if (!cachedAnalysis || !cachedAnalysis.exists) {
    return `<div style="background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px;margin-bottom:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;">
      <div>
        <div style="font-size:13px;font-weight:600;margin-bottom:3px;">AI Weakness Analysis</div>
        <div style="font-size:12px;color:var(--ink-soft);">Compare your mistakes against standard business &amp; casual English</div>
      </div>
      <button class="btn btn-primary btn-sm" onclick="runAnalysis()" id="analysis-btn">Analyse now</button>
    </div>`;
  }
  const a = cachedAnalysis;
  return `<div style="background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px;margin-bottom:14px;">
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
      <div style="font-size:12px;font-weight:600;color:var(--ink-soft);text-transform:uppercase;letter-spacing:.4px;">AI Weakness Analysis</div>
      <div style="display:flex;align-items:center;gap:8px;">
        <span style="font-size:11px;color:var(--ink-soft);">${esc(a.generated_at||'')}</span>
        <button class="btn btn-secondary btn-sm" onclick="runAnalysis()" id="analysis-btn">Refresh</button>
      </div>
    </div>
    <div style="margin-bottom:12px;">
      <div style="font-size:12px;font-weight:600;margin-bottom:6px;">Top 3 patterns to fix:</div>
      ${(a.top3||[]).map((t,i)=>`
        <div style="border:1px solid var(--line);border-radius:7px;padding:10px;margin-bottom:6px;">
          <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
            <span style="font-size:11px;font-weight:700;color:white;background:var(--wrong);border-radius:4px;padding:1px 7px;">#${i+1}</span>
            <span style="font-size:13px;font-weight:600;">${esc(t.title)}</span>
            <span class="chip chip-${t.context==='both'?'grammar':t.context}">${esc(t.context)}</span>
            <span style="font-size:11px;color:var(--ink-soft);margin-left:auto;">${t.count} cases</span>
          </div>
          <div style="font-size:12px;color:var(--ink-soft);margin-bottom:6px;">${esc(t.detail)}</div>
          <div style="font-size:12px;background:var(--surface-2);padding:6px 10px;border-radius:5px;">
            <span class="wrong-inline">${esc(t.example_wrong)}</span>
            <span style="color:var(--ink-soft);"> → </span>
            <span class="correct-inline">${esc(t.example_right)}</span>
          </div>
        </div>`).join('')}
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
      <div style="background:var(--surface-2);border-radius:7px;padding:10px;">
        <div style="font-size:11px;font-weight:600;color:var(--cat-grammar);margin-bottom:4px;">Business English gaps</div>
        <div style="font-size:12px;color:var(--ink-soft);">${esc(a.business_gaps||'')}</div>
      </div>
      <div style="background:var(--surface-2);border-radius:7px;padding:10px;">
        <div style="font-size:11px;font-weight:600;color:var(--cat-phrasing);margin-bottom:4px;">Casual English gaps</div>
        <div style="font-size:12px;color:var(--ink-soft);">${esc(a.casual_gaps||'')}</div>
      </div>
    </div>
    <div style="background:#f0f9f4;border:1px solid #a7d7b8;border-radius:7px;padding:10px;">
      <div style="font-size:11px;font-weight:600;color:var(--correct);margin-bottom:5px;">Quick wins</div>
      ${(a.quick_wins||[]).map(q=>`<div style="font-size:12px;color:var(--ink-soft);margin-bottom:3px;">• ${esc(q)}</div>`).join('')}
    </div>
  </div>`;
}

async function runAnalysis() {
  const btn = document.getElementById('analysis-btn');
  if (btn) { btn.disabled=true; btn.textContent='Analysing...'; }
  try {
    const r = await fetch('/api/analysis/generate', {method:'POST'});
    const data = await r.json();
    if (data.error) { showToast('Error: ' + data.error); }
    else { cachedAnalysis = data; showToast('Analysis updated'); }
  } catch(e) { showToast('Network error'); }
  renderBrowse();
}

async function loadAnalysis() {
  const r = await fetch('/api/analysis').catch(()=>null);
  if (r && r.ok) cachedAnalysis = await r.json();
}

function renderBrowse() {
  const sorted = [...mistakes].sort((a,b) => {
    if (!browseSearch && browseFilter==='all' && browseContextFilter==='all') {
      return mistakeScore(b) - mistakeScore(a);
    }
    return 0;
  });
  const filtered = sorted.filter(m => {
    const q = browseSearch.toLowerCase();
    const matchQ = !q || m.wrong.toLowerCase().includes(q) || m.correct.toLowerCase().includes(q) || (m.noteEN||'').toLowerCase().includes(q) || (m.noteZH||'').toLowerCase().includes(q);
    const matchCat = browseFilter==='all' || m.category===browseFilter;
    const matchCtx = browseContextFilter==='all' || (m.context||'unknown')===browseContextFilter;
    return matchQ && matchCat && matchCtx;
  });
  document.getElementById('main').innerHTML = `
    ${!browseSearch && browseFilter==='all' && browseContextFilter==='all' ? renderHotlist() : ''}
    ${!browseSearch && browseFilter==='all' && browseContextFilter==='all' ? renderAnalysisBlock() : ''}
    <div class="search-row"><input type="text" placeholder="Search..." value="${esc(browseSearch)}" oninput="browseSearch=this.value;renderBrowse()" id="browse-search"></div>
    <div class="filter-chips">
      ${['all','spelling','grammar','phrasing','vocabulary'].map(c=>`<span class="filter-chip ${browseFilter===c?'active':''}" onclick="setBrowseFilter('${c}')">${c==='all'?'All':c[0].toUpperCase()+c.slice(1)}</span>`).join('')}
    </div>
    <div class="filter-chips">
      ${['all','business','casual'].map(c=>`<span class="filter-chip ${browseContextFilter===c?'active':''}" onclick="setBrowseCtx('${c}')">${c==='all'?'All contexts':c[0].toUpperCase()+c.slice(1)}</span>`).join('')}
    </div>
    <div style="font-size:12px;color:var(--ink-soft);margin-bottom:10px;">${filtered.length} result${filtered.length!==1?'s':''} ${!browseSearch&&browseFilter==='all'&&browseContextFilter==='all'?'· sorted by priority':''}</div>
    ${filtered.length ? filtered.map(m=>`
      <div class="mistake-row">
        <div class="mistake-row-top">
          <span class="wrong-text content-font">${esc(m.wrong)}</span>
          <span class="arrow">→</span>
          <span class="correct-text content-font">${esc(m.correct)}</span>${speakBtn(m.correct)}
          <span class="chip chip-${m.category}">${m.category}</span>
          <span class="chip chip-${m.context||'unknown'}">${m.context||'?'}</span>
          <span class="dot dot-${m.status}" title="${m.status}"></span>
        </div>
        <div class="mistake-note">${esc(getNote(m))}</div>
        <div class="mistake-row-actions">
          <button class="btn btn-secondary btn-sm" onclick="openEdit('${m.id}')">Edit</button>
          <button class="btn btn-danger btn-sm" onclick="deleteMistake('${m.id}','${esc(m.wrong)}')">Delete</button>
          ${m.source?`<span class="source-label">${esc(m.source)}</span>`:''}
        </div>
      </div>`).join('') : '<div class="empty">No results.</div>'}
    <div style="margin-top:20px;display:flex;gap:8px;flex-wrap:wrap;">
      <button class="btn btn-secondary btn-sm" onclick="exportData()">Export JSON</button>
      <label class="btn btn-secondary btn-sm" style="cursor:pointer;">Import JSON<input type="file" accept=".json" style="display:none" onchange="importData(event)"></label>
      <button class="btn btn-danger btn-sm" onclick="resetData()">Reset to starter set</button>
    </div>`;
  setTimeout(()=>{ const el=document.getElementById('browse-search'); if(el&&browseSearch){el.focus();el.setSelectionRange(el.value.length,el.value.length);} },0);
}
function setBrowseFilter(cat) { browseFilter=cat; renderBrowse(); }
function setBrowseCtx(ctx) { browseContextFilter=ctx; renderBrowse(); }

// ── Add ───────────────────────────────────────────────────────────────────────
function renderAdd() {
  document.getElementById('main').innerHTML = `
    <div class="card">
      <h3 style="font-size:15px;font-weight:600;margin-bottom:16px;">Add a mistake</h3>
      <div class="form-group"><label>Wrong *</label><input type="text" id="add-wrong" placeholder="The incorrect version"></div>
      <div class="form-group"><label>Correct *</label><input type="text" id="add-correct" placeholder="The corrected version"></div>
      <div class="form-group"><label>Category *</label>
        <select id="add-category"><option value="spelling">Spelling</option><option value="grammar">Grammar</option><option value="phrasing">Phrasing</option><option value="vocabulary">Vocabulary</option></select>
      </div>
      <div class="form-group"><label>Context *</label>
        <select id="add-context"><option value="business">Business</option><option value="casual">Casual</option></select>
      </div>
      <div class="form-group"><label>Note (EN)</label><textarea class="form-ta" id="add-note-en" placeholder="Explanation in English"></textarea></div>
      <div class="form-group"><label>Note (中文)</label><textarea class="form-ta" id="add-note-zh" placeholder="中文說明"></textarea></div>
      <div class="form-group"><label>Source</label><input type="text" id="add-source" placeholder="e.g. OCP email, Jun 2026"></div>
      <button class="btn btn-primary" onclick="addMistake()" style="width:100%">Save to Notebook</button>
    </div>`;
}
async function addMistake() {
  const wrong=document.getElementById('add-wrong').value.trim();
  const correct=document.getElementById('add-correct').value.trim();
  const category=document.getElementById('add-category').value;
  const context=document.getElementById('add-context').value;
  const noteEN=document.getElementById('add-note-en').value.trim();
  const noteZH=document.getElementById('add-note-zh').value.trim();
  const source=document.getElementById('add-source').value.trim();
  if(!wrong||!correct){showToast('Wrong and Correct are required');return;}
  await fetch('/api/mistakes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({wrong,correct,category,context,noteEN,noteZH,source})});
  await loadMistakes(); fcQueue=[];
  showToast('Added to notebook');
  switchTab('browse');
}

// ── Coach ─────────────────────────────────────────────────────────────────────
const HINTS = [
  'Please check this email I wrote:',
  'Is this sentence natural? "..."',
  'How do I say ___ in a business email?',
  'What is the difference between ___ and ___?',
  'Translate and help me reply to this email:',
  'Is this casual English OK? "..."',
];

function updateHeaderProfile() {
  const el = document.getElementById('profile-status');
  const btn = document.getElementById('profile-btn');
  if (!el || !btn) return;
  el.textContent = profileExists ? '✓ Profile loaded' : 'No profile yet';
  btn.textContent = profileExists ? 'Refresh profile' : 'Generate profile from mistakes';
}

function renderCoachShell() {
  updateHeaderProfile();
  document.getElementById('main').innerHTML = `
    <div class="coach-wrap">
      <div class="chat-history" id="chat-history">
        <div class="msg msg-ai"><div class="msg-avatar">🎓</div><div class="msg-bubble">Loading history...</div></div>
      </div>
      <div class="chat-input-area">
        <div id="image-preview-bar" style="display:none;padding:6px 0;display:none;gap:6px;flex-wrap:wrap;"></div>
        <div class="chat-input-row">
          <label class="img-upload-btn" title="Attach image" style="padding:9px 10px;background:var(--surface-2);border:1px solid var(--line);border-radius:10px;cursor:pointer;font-size:16px;display:flex;align-items:center;align-self:flex-end;">
            📎<input type="file" id="img-input" accept="image/*" multiple style="display:none" onchange="handleImageSelect(event)">
          </label>
          <textarea id="coach-input" placeholder="Ask me anything — paste an email, a sentence, or just chat in English or Chinese..." onkeydown="handleInputKey(event)" onpaste="handlePaste(event)"></textarea>
          <button class="send-btn" id="send-btn" onclick="sendCoach()">Send</button>
        </div>
      </div>
    </div>`;
}

async function renderCoach() {
  renderCoachShell();
  try {
    const r = await fetch('/api/coach/history');
    const history = await r.json();
    coachMessages = history.map(h => ({role: h.role, content: h.content, mistakes:[]}));
  } catch(e) { coachMessages = []; }
  const hist = document.getElementById('chat-history');
  if (hist) {
    hist.innerHTML = coachMessages.length === 0 ? renderWelcome() : coachMessages.map((m,i)=>renderMsg(m,i)).join('');
  }
  scrollChat();
}

function renderWelcome() {
  return `<div class="msg msg-ai">
    <div class="msg-avatar">🎓</div>
    <div class="msg-bubble">Hi! I am your personal English coach.<br><br>
You can paste an email for me to check, ask how to say something, request a draft reply, or just chat in English to practise. I will automatically detect whether you are writing business English or casual English and give feedback based on the right standard.<br><br>
What would you like to work on today?</div>
  </div>`;
}

function renderMsg(msg, idx) {
  const isUser = msg.role === 'user';
  if (isUser) {
    const text = msg.displayText || (typeof msg.content === 'string' ? msg.content : '');
    const imgs = msg.images || [];
    return `<div class="msg msg-user">
      <div class="msg-avatar">你</div>
      <div class="msg-bubble">
        ${imgs.map(src=>`<img src="${src}" style="max-width:100%;border-radius:6px;margin-bottom:4px;display:block;">`).join('')}
        ${text ? esc(text) : ''}
      </div>
    </div>`;
  }
  return `<div class="msg msg-ai" id="msg-${idx}">
    <div class="msg-avatar">🎓</div>
    <div>
      <div class="msg-bubble">${esc(msg.content)}</div>
      ${msg.mistakes && msg.mistakes.length ? renderMistakesFound(msg.mistakes, idx) : ''}
    </div>
  </div>`;
}

function renderMistakesFound(mlist, msgIdx) {
  if (!mlist.length) return '';
  return `<div class="mistakes-found">
    <div class="mistakes-found-title">✓ ${mlist.length} mistake${mlist.length!==1?'s':''} auto-saved to notebook</div>
    ${mlist.map(m=>`
      <div class="mistake-item">
        <div class="mistake-item-body">
          <span class="wrong-inline">${esc(m.wrong)}</span>
          <span style="color:var(--ink-soft);font-size:12px;"> → </span>
          <span class="correct-inline">${esc(m.correct)}</span>
          <span class="chip chip-${m.category}" style="margin-left:4px;">${m.category}</span>
          <span class="chip chip-${m.context||'unknown'}" style="margin-left:2px;">${m.context||'?'}</span>
          <div style="font-size:11px;color:var(--ink-soft);margin-top:3px;">${esc(noteLang==='zh'?m.noteZH:m.noteEN)}</div>
        </div>
      </div>`).join('')}
  </div>`;
}

async function saveMistakesFromChat(msgIdx, count) {
  const msg = coachMessages.find((_,i) => {
    const aiIdx = coachMessages.filter((m,j)=>m.role==='assistant'&&j<=i).length - 1;
    return false;
  });
  // find the right message's mistakes
  let aiCount = -1;
  let targetMistakes = null;
  for (let i=0; i<coachMessages.length; i++) {
    if (coachMessages[i].role === 'assistant') {
      aiCount++;
      if (aiCount === msgIdx - Math.floor(coachMessages.length/2)) {
        targetMistakes = coachMessages[i].mistakes;
        break;
      }
    }
  }
  // simpler: just collect from checkboxes
  const toSave = [];
  for (let i=0; i<count; i++) {
    const cb = document.getElementById('cm-' + msgIdx + '-' + i);
    if (cb && cb.checked) {
      // find mistakes stored on message
      const aiMsgs = coachMessages.filter(m=>m.role==='assistant');
      // msgIdx corresponds to which AI message in sequence
      // We stored mistakes on the message object
    }
  }
  // Simpler approach: re-scan all AI messages for this msgIdx
  const aiMessages = coachMessages.filter(m => m.role === 'assistant' && m.mistakes);
  // msgIdx is the index in coachMessages array
  const targetMsg = coachMessages[msgIdx];
  if (!targetMsg || !targetMsg.mistakes) { showToast('Could not find mistakes'); return; }
  let added = 0;
  const existing = new Set(mistakes.map(m=>(m.wrong+'|'+m.correct).toLowerCase()));
  for (let i=0; i<targetMsg.mistakes.length; i++) {
    const cb = document.getElementById('cm-' + msgIdx + '-' + i);
    if (!cb || !cb.checked) continue;
    const m = targetMsg.mistakes[i];
    const key = (m.wrong+'|'+m.correct).toLowerCase();
    if (existing.has(key)) continue;
    await fetch('/api/mistakes', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({wrong:m.wrong, correct:m.correct, category:m.category,
        context:m.context||'unknown', noteEN:m.noteEN||'', noteZH:m.noteZH||''})});
    added++;
  }
  await loadMistakes();
  fcQueue = [];
  showToast(added + ' saved to notebook');
}

let pendingImages = []; // [{base64, mediaType, previewUrl}]

function handleImageSelect(e) {
  for (const file of e.target.files) addImageFile(file);
  e.target.value = '';
}

function handlePaste(e) {
  for (const item of e.clipboardData.items) {
    if (item.type.startsWith('image/')) {
      e.preventDefault();
      addImageFile(item.getAsFile());
    }
  }
}

function addImageFile(file) {
  const reader = new FileReader();
  reader.onload = ev => {
    const dataUrl = ev.target.result;
    const base64 = dataUrl.split(',')[1];
    const mediaType = file.type || 'image/png';
    pendingImages.push({base64, mediaType, previewUrl: dataUrl});
    renderImagePreviews();
  };
  reader.readAsDataURL(file);
}

function renderImagePreviews() {
  const bar = document.getElementById('image-preview-bar');
  if (!bar) return;
  if (pendingImages.length === 0) { bar.style.display = 'none'; return; }
  bar.style.display = 'flex';
  bar.innerHTML = pendingImages.map((img, i) => `
    <div style="position:relative;display:inline-block;">
      <img src="${img.previewUrl}" style="height:60px;border-radius:6px;border:1px solid var(--line);object-fit:cover;">
      <button onclick="removeImage(${i})" style="position:absolute;top:-6px;right:-6px;width:18px;height:18px;border-radius:50%;background:var(--wrong);color:white;border:none;cursor:pointer;font-size:11px;line-height:1;display:flex;align-items:center;justify-content:center;">✕</button>
    </div>`).join('');
}

function removeImage(i) {
  pendingImages.splice(i, 1);
  renderImagePreviews();
}

async function sendCoach() {
  const ta = document.getElementById('coach-input');
  const text = ta.value.trim();
  const images = [...pendingImages];
  if (!text && images.length === 0) return;
  ta.value = '';
  ta.style.height = '';
  pendingImages = [];
  renderImagePreviews();

  // Build content (text + images for Grok API)
  let userContent;
  if (images.length > 0) {
    userContent = [
      ...images.map(img => ({type:'image', source:{type:'base64', media_type:img.mediaType, data:img.base64}})),
      {type:'text', text: text || 'Please check this image.'}
    ];
  } else {
    userContent = text;
  }

  // Add user message
  coachMessages.push({role:'user', content: userContent, displayText: text, images: images.map(i=>i.previewUrl)});

  // Re-render with typing indicator
  const hist = document.getElementById('chat-history');
  if (hist) {
    hist.innerHTML = coachMessages.map((m,i)=>renderMsg(m,i)).join('') +
      `<div class="msg msg-ai" id="typing-indicator">
        <div class="msg-avatar">🎓</div>
        <div class="msg-bubble"><div class="typing"><span></span><span></span><span></span></div></div>
      </div>`;
    scrollChat();
  }

  const btn = document.getElementById('send-btn');
  if (btn) btn.disabled = true;

  try {
    const r = await fetch('/api/coach', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({messages: coachMessages.map(m=>({role:m.role, content:m.content}))})
    });
    // Note: m.content is already in correct format (string or array with image blocks)
    const data = await r.json();
    if (data.error) {
      coachMessages.push({role:'assistant', content:'Error: ' + data.error, mistakes:[]});
    } else {
      coachMessages.push({role:'assistant', content:data.reply, mistakes:data.mistakes||[]});
    }
  } catch(e) {
    coachMessages.push({role:'assistant', content:'Network error. Please try again.', mistakes:[]});
  }

  // Update DOM directly — don't re-fetch from DB (would lose in-memory state)
  const hist2 = document.getElementById('chat-history');
  if (hist2) hist2.innerHTML = coachMessages.map((m,i)=>renderMsg(m,i)).join('');
  const btn2 = document.getElementById('send-btn');
  if (btn2) btn2.disabled = false;
  scrollChat();
}

function handleInputKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendCoach(); }
  // Auto-resize
  const ta = e.target;
  ta.style.height = 'auto';
  ta.style.height = Math.min(ta.scrollHeight, 160) + 'px';
}

function useHint(text) {
  const ta = document.getElementById('coach-input');
  if (ta) { ta.value = text; ta.focus(); }
}

async function clearChat() {
  if (!confirm('Clear all chat history?')) return;
  await fetch('/api/coach/history', {method:'DELETE'});
  coachMessages = [];
  renderCoach();
}

async function generateProfile() {
  showToast('Analysing your mistakes...');
  try {
    const r = await fetch('/api/profile/generate', {method:'POST'});
    const data = await r.json();
    if (data.error) { showToast('Error: ' + data.error); return; }
    profileExists = true;
    showToast('Profile updated!');
    updateHeaderProfile();
    renderCoach();
  } catch(e) {
    showToast('Network error');
  }
}

function scrollChat() {
  setTimeout(()=>{ const h=document.getElementById('chat-history'); if(h)h.scrollTop=h.scrollHeight; }, 50);
}

// ── Edit modal ────────────────────────────────────────────────────────────────
function openEdit(id) {
  const m = mistakes.find(x=>x.id===id); if(!m) return;
  document.getElementById('edit-id').value=m.id;
  document.getElementById('edit-wrong').value=m.wrong;
  document.getElementById('edit-correct').value=m.correct;
  document.getElementById('edit-category').value=m.category;
  document.getElementById('edit-context').value=m.context||'unknown';
  document.getElementById('edit-note-en').value=m.noteEN;
  document.getElementById('edit-note-zh').value=m.noteZH;
  document.getElementById('edit-source').value=m.source||'';
  document.getElementById('edit-modal').style.display='flex';
}
function closeModal() { document.getElementById('edit-modal').style.display='none'; }
async function saveEdit() {
  const id=document.getElementById('edit-id').value;
  await fetch('/api/mistakes/'+id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({
    wrong:document.getElementById('edit-wrong').value.trim(),
    correct:document.getElementById('edit-correct').value.trim(),
    category:document.getElementById('edit-category').value,
    context:document.getElementById('edit-context').value,
    noteEN:document.getElementById('edit-note-en').value.trim(),
    noteZH:document.getElementById('edit-note-zh').value.trim(),
    source:document.getElementById('edit-source').value.trim(),
  })});
  await loadMistakes(); closeModal(); renderTab(); showToast('Saved');
}

// ── Delete / Export / Import / Reset ─────────────────────────────────────────
async function deleteMistake(id, wrong) {
  if(!confirm('Delete "' + wrong + '"?')) return;
  await fetch('/api/mistakes/'+id,{method:'DELETE'});
  await loadMistakes(); fcQueue=fcQueue.filter(m=>m.id!==id); renderTab(); showToast('Deleted');
}
async function exportData() {
  const r=await fetch('/api/export'); const data=await r.json();
  const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
  const a=document.createElement('a'); a.href=URL.createObjectURL(blob);
  a.download='english-notebook-'+new Date().toISOString().slice(0,10)+'.json'; a.click();
}
async function importData(evt) {
  const file=evt.target.files[0]; if(!file) return;
  const text=await file.text(); let items;
  try{items=JSON.parse(text);}catch{showToast('Invalid JSON');return;}
  if(!Array.isArray(items)){showToast('Expected a JSON array');return;}
  const mode=confirm('Replace all data?\n\nOK = Replace\nCancel = Merge')?'replace':'merge';
  const r=await fetch('/api/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items,mode})});
  const data=await r.json(); await loadMistakes(); fcQueue=[];
  showToast('Imported '+data.added+' items'); renderTab();
}
async function resetData() {
  if(!confirm('Reset to 25 starter mistakes? All your data will be deleted.')) return;
  await fetch('/api/mistakes/reset',{method:'POST'});
  await loadMistakes(); fcQueue=[]; showToast('Reset done'); renderTab();
}

// ── Utils ─────────────────────────────────────────────────────────────────────
function esc(s) {
  return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function speak(text) {
  if (!text || !window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const fire = () => {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = 'en-US';
    u.rate = 0.49;
    const voices = window.speechSynthesis.getVoices();
    const us = voices.find(v => v.lang === 'en-US' && v.name.toLowerCase().includes('samantha')) ||
               voices.find(v => v.lang === 'en-US' && !v.name.toLowerCase().includes('google')) ||
               voices.find(v => v.lang === 'en-US') || null;
    if (us) u.voice = us;
    window.speechSynthesis.speak(u);
  };
  // Small delay lets cancel() finish before speaking again
  setTimeout(fire, 120);
}

function speakBtn(text) {
  return `<button onclick="event.stopPropagation();speak('${esc(text)}')" title="Pronounce" style="background:none;border:none;cursor:pointer;font-size:14px;padding:2px 4px;opacity:.6;transition:opacity .15s;flex-shrink:0;" onmouseover="this.style.opacity=1" onmouseout="this.style.opacity=.6">🔊</button>`;
}
function showToast(msg) {
  const t=document.getElementById('toast'); t.textContent=msg; t.classList.add('show');
  setTimeout(()=>t.classList.remove('show'),2800);
}
document.getElementById('edit-modal').addEventListener('click',e=>{if(e.target===document.getElementById('edit-modal'))closeModal();});
init();
</script>
</body>
</html>"""


@app.route("/")
def index():
    return render_template_string(HTML)


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    print(f"Starting English Notebook at http://localhost:{port}")
    app.run(debug=False, host="0.0.0.0", port=port)
