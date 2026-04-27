import os
import re
import json
import time
import uuid
import threading
import subprocess
import sys
from pathlib import Path
from datetime import datetime

import requests
from flask import Flask, request, jsonify, send_from_directory, session, Response
from flask_cors import CORS
import pdfplumber

# ── OpenRouter config ────────────────────────────────────────────────────────
OPENROUTER_API_KEY = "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"
OPENROUTER_URL     = "https://openrouter.ai/api/v1/chat/completions"
CHAT_MODEL         = "openai/gpt-4o-mini"
MAX_RESUME_CHARS   = 12_000

# ── ElevenLabs config ─────────────────────────────────────────────────────────
# INSERT YOUR ELEVENLABS API KEY HERE
ELEVENLABS_API_KEY = "3b75860bb102f8ba0d7e6e663453a005ab74f707963972f61e660fca588720ec"

# Voice IDs — find yours at https://elevenlabs.io/voice-library
# Default: "Rachel" (calm, professional female voice)
ELEVENLABS_VOICE_ID_INTERVIEW  = "Ms9OTvWb99V6DwRHZn6q"   # Rachel — interviewer voice
ELEVENLABS_VOICE_ID_COMPANION  = "Ms9OTvWb99V6DwRHZn6q"   # Bella  — mentor voice

ELEVENLABS_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
ELEVENLABS_STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"

# ── Flask app ────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder="UI", static_url_path="")
app.secret_key = os.urandom(24)
CORS(app, supports_credentials=True)

UPLOAD_FOLDER = Path(__file__).parent / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)

# In-memory session store (keyed by session_id cookie)
#   { session_id: { github_url, leetcode_url, resume_path, resume_text,
#                   github_data, leetcode_data, analysis, skills } }
SESSION_STORE: dict[str, dict] = {}

# ── Helpers ──────────────────────────────────────────────────────────────────

def _openrouter_chat(messages: list, model: str = CHAT_MODEL, timeout: int = 90) -> str:
    """Call OpenRouter and return the assistant reply text."""
    resp = requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"model": model, "messages": messages},
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _extract_pdf_text(pdf_path: str) -> str:
    with pdfplumber.open(pdf_path) as pdf:
        pages = [p.extract_text() or "" for p in pdf.pages]
    text = "\n\n".join(pages)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:MAX_RESUME_CHARS]


def _fetch_github(url: str) -> dict:
    """Return dict with username, events summary, stats."""
    # Extract username from URL
    username = url.rstrip("/").split("/")[-1]
    try:
        r = requests.get(
            f"https://api.github.com/users/{username}/events/public",
            timeout=10,
        )
        r.raise_for_status()
        events = r.json()[:15]
        summary = [f"{e.get('type','Activity')} in {e.get('repo',{}).get('name','?')}"
                   for e in events]
        # Fetch basic profile
        rp = requests.get(f"https://api.github.com/users/{username}", timeout=10)
        profile = rp.json() if rp.ok else {}
        return {
            "username": username,
            "summary": "\n".join(summary) if summary else "No recent public activity.",
            "public_repos": profile.get("public_repos", 0),
            "followers": profile.get("followers", 0),
            "bio": profile.get("bio", ""),
        }
    except Exception as e:
        return {"username": username, "summary": f"Error: {e}", "public_repos": 0,
                "followers": 0, "bio": ""}


def _fetch_leetcode(url: str) -> dict:
    username = url.rstrip("/").split("/")[-1]
    try:
        r = requests.get(
            f"https://leetcode-stats-api.herokuapp.com/{username}",
            timeout=10,
        )
        r.raise_for_status()
        d = r.json()
        if d.get("status") == "success":
            return {
                "username": username,
                "totalSolved": d.get("totalSolved", 0),
                "easySolved": d.get("easySolved", 0),
                "mediumSolved": d.get("mediumSolved", 0),
                "hardSolved": d.get("hardSolved", 0),
                "acceptanceRate": d.get("acceptanceRate", 0),
                "ranking": d.get("ranking", 0),
            }
        return {"username": username, "error": "Profile not found or private."}
    except Exception as e:
        return {"username": username, "error": str(e)}


def _extract_skills(resume_text: str) -> list[str]:
    """Ask LLM to extract a concise list of tech skills from resume."""
    try:
        reply = _openrouter_chat([
            {"role": "system", "content": "Extract a comma-separated list of technical skills from the resume. Return ONLY the comma-separated list, nothing else."},
            {"role": "user", "content": resume_text[:4000]},
        ], timeout=30)
        return [s.strip() for s in reply.split(",") if s.strip()][:20]
    except Exception:
        return []


# ── Static pages ─────────────────────────────────────────────────────────────

@app.route("/")
def serve_index():
    return send_from_directory("UI", "index.html")

@app.route("/<path:filename>")
def serve_static(filename):
    return send_from_directory("UI", filename)


# ── API: Analyze profile ──────────────────────────────────────────────────────

@app.route("/api/analyze", methods=["POST"])
def analyze():
    """
    Accepts multipart/form-data:
      github_url    string
      leetcode_url  string
      resume        file (PDF)
    Returns JSON with analysis data + session_id.
    """
    github_url   = request.form.get("github_url", "").strip()
    leetcode_url = request.form.get("leetcode_url", "").strip()
    resume_file  = request.files.get("resume")

    if not github_url or not leetcode_url or not resume_file:
        return jsonify({"error": "Please provide GitHub URL, LeetCode URL, and a resume PDF."}), 400

    # Save resume
    session_id  = str(uuid.uuid4())
    resume_path = UPLOAD_FOLDER / f"{session_id}_resume.pdf"
    resume_file.save(str(resume_path))

    # Extract resume text
    try:
        resume_text = _extract_pdf_text(str(resume_path))
    except Exception as e:
        return jsonify({"error": f"Could not read PDF: {e}"}), 400

    # Fetch profiles
    github_data   = _fetch_github(github_url)
    leetcode_data = _fetch_leetcode(leetcode_url)

    # Extract skills for interview questions
    skills = _extract_skills(resume_text)

    # Generate AI analysis report
    prompt = f"""You are a Senior Technical Career Coach.

GitHub Activity for {github_data['username']}:
{github_data['summary']}

LeetCode Stats for {leetcode_data.get('username','')}:
Total Solved: {leetcode_data.get('totalSolved', 'N/A')}
Easy: {leetcode_data.get('easySolved','N/A')} | Medium: {leetcode_data.get('mediumSolved','N/A')} | Hard: {leetcode_data.get('hardSolved','N/A')}
Ranking: {leetcode_data.get('ranking', 'N/A')}

Resume Summary (first 3000 chars):
{resume_text[:3000]}

Provide a JSON object with these keys (respond ONLY with valid JSON, no markdown):
{{
  "gap_analysis": "2-3 sentences identifying key technical gaps",
  "strengths": ["strength 1", "strength 2", "strength 3"],
  "weaknesses": ["weakness 1", "weakness 2", "weakness 3"],
  "roadmap_week1_2": "what to focus on weeks 1-2",
  "roadmap_week3_4": "what to focus on weeks 3-4",
  "project_recommendation": "one project recommendation",
  "resume_score": <integer 0-100>,
  "github_score": <integer 0-100>,
  "leetcode_score": <integer 0-100>,
  "overall_score": <integer 0-100>
}}"""

    try:
        raw = _openrouter_chat([{"role": "user", "content": prompt}], timeout=60)
        # Strip any markdown code fences
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        analysis = json.loads(raw.strip())
    except Exception as e:
        analysis = {
            "gap_analysis": "Analysis unavailable. Please try again.",
            "strengths": ["GitHub activity detected", "LeetCode profile found", "Resume uploaded"],
            "weaknesses": ["Could not generate detailed analysis", "API error occurred"],
            "roadmap_week1_2": "Focus on DSA fundamentals",
            "roadmap_week3_4": "Build projects aligned with your skills",
            "project_recommendation": "Build a full-stack CRUD application",
            "resume_score": 70,
            "github_score": 65,
            "leetcode_score": 60,
            "overall_score": 65,
        }

    # Store session
    SESSION_STORE[session_id] = {
        "github_url":    github_url,
        "leetcode_url":  leetcode_url,
        "resume_path":   str(resume_path),
        "resume_text":   resume_text,
        "github_data":   github_data,
        "leetcode_data": leetcode_data,
        "analysis":      analysis,
        "skills":        skills,
        "chat_history_interview": [],
        "chat_history_companion": [],
    }

    return jsonify({
        "session_id":   session_id,
        "github":       github_data,
        "leetcode":     leetcode_data,
        "skills":       skills,
        "analysis":     analysis,
    })


# ── API: Interview chat ───────────────────────────────────────────────────────

@app.route("/api/interview/chat", methods=["POST"])
def interview_chat():
    """
    Body: { session_id, message }
    Returns: { reply }
    AI asks interview questions based on resume skills.
    """
    data       = request.get_json()
    session_id = data.get("session_id", "")
    user_msg   = data.get("message", "").strip()

    sess = SESSION_STORE.get(session_id, {})
    skills      = sess.get("skills", [])
    resume_text = sess.get("resume_text", "")
    history     = sess.get("chat_history_interview", [])

    # Build system prompt
    skills_str  = ", ".join(skills) if skills else "software development"
    system_prompt = f"""You are an expert technical interviewer conducting a live mock interview.
The candidate's key skills are: {skills_str}.
Based on their resume, ask relevant technical and behavioral interview questions.
Keep responses concise (2-4 sentences). After the candidate answers, ask a follow-up or new question.
Always stay in interviewer mode."""

    messages = [{"role": "system", "content": system_prompt}]

    # Add history (keep last 10 turns)
    for turn in history[-10:]:
        messages.append({"role": "user",      "content": turn["user"]})
        messages.append({"role": "assistant", "content": turn["ai"]})

    # If no prior history, start with first question
    if not history and not user_msg:
        user_msg = "Please start the interview."

    messages.append({"role": "user", "content": user_msg})

    try:
        reply = _openrouter_chat(messages, timeout=45)
    except Exception as e:
        reply = f"Sorry, I encountered an error: {e}. Please try again."

    # Save history
    history.append({"user": user_msg, "ai": reply})
    if session_id in SESSION_STORE:
        SESSION_STORE[session_id]["chat_history_interview"] = history

    return jsonify({"reply": reply})


# ── API: Interview start (spawn open_cv_interview.py) ────────────────────────

@app.route("/api/interview/start", methods=["POST"])
def interview_start():
    """Start the OpenCV interview fraud detector as a background subprocess."""
    script_path = Path(__file__).parent / "open_cv_interview.py"
    if not script_path.exists():
        return jsonify({"error": "open_cv_interview.py not found"}), 404
    try:
        proc = subprocess.Popen(
            [sys.executable, str(script_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return jsonify({"status": "started", "pid": proc.pid})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── API: Companion mode analyze ───────────────────────────────────────────────

@app.route("/api/companion/analyze", methods=["POST"])
def companion_analyze():
    """
    Body: { session_id }
    Returns rich data for companion_mode.html charts + suggestions.
    """
    data       = request.get_json()
    session_id = data.get("session_id", "")
    sess       = SESSION_STORE.get(session_id, {})

    github_data   = sess.get("github_data",   {})
    leetcode_data = sess.get("leetcode_data", {})
    analysis      = sess.get("analysis",      {})
    resume_text   = sess.get("resume_text",   "")
    skills        = sess.get("skills",        [])

    # Build chart data
    lc_total  = leetcode_data.get("totalSolved",  0)
    lc_easy   = leetcode_data.get("easySolved",   0)
    lc_medium = leetcode_data.get("mediumSolved", 0)
    lc_hard   = leetcode_data.get("hardSolved",   0)

    # Resume analysis via LLM
    try:
        resume_prompt = f"""Analyze this resume briefly. Return ONLY valid JSON with keys:
{{
  "optimization_score": <integer 0-100>,
  "improvements": ["improvement 1", "improvement 2", "improvement 3"],
  "optimized_items": ["item already good 1", "item already good 2"],
  "weakness_analysis": "2 sentences on technical weaknesses",
  "strength_summary": "2 sentences on notable strengths"
}}
Resume:
{resume_text[:3000]}"""
        raw = _openrouter_chat([{"role": "user", "content": resume_prompt}], timeout=45)
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        resume_analysis = json.loads(raw.strip())
    except Exception:
        resume_analysis = {
            "optimization_score": analysis.get("resume_score", 72),
            "improvements": ["Add quantified metrics to achievements", "Include open-source contributions", "Tailor resume for specific job descriptions"],
            "optimized_items": ["Technical skills section is well-organized", "Education details are clear"],
            "weakness_analysis": "Resume lacks quantified impact metrics.",
            "strength_summary": "Strong technical skill coverage.",
        }

    return jsonify({
        "github": github_data,
        "leetcode": {
            **leetcode_data,
            "chart": {
                "easy":   lc_easy,
                "medium": lc_medium,
                "hard":   lc_hard,
                "total":  lc_total,
            }
        },
        "scores": {
            "resume":   analysis.get("resume_score",   70),
            "github":   analysis.get("github_score",   65),
            "leetcode": analysis.get("leetcode_score", 60),
            "overall":  analysis.get("overall_score",  65),
        },
        "ai_insights": {
            "gap_analysis":             analysis.get("gap_analysis", ""),
            "strengths":                analysis.get("strengths", []),
            "weaknesses":               analysis.get("weaknesses", []),
            "roadmap_week1_2":          analysis.get("roadmap_week1_2", ""),
            "roadmap_week3_4":          analysis.get("roadmap_week3_4", ""),
            "project_recommendation":   analysis.get("project_recommendation", ""),
        },
        "resume_analysis": resume_analysis,
        "skills": skills,
    })


# ── API: Companion chat (AI mentor) ──────────────────────────────────────────

@app.route("/api/companion/chat", methods=["POST"])
def companion_chat():
    """
    Body: { session_id, message }
    Returns: { reply }
    AI mentor provides career guidance.
    """
    data       = request.get_json()
    session_id = data.get("session_id", "")
    user_msg   = data.get("message", "").strip()

    sess        = SESSION_STORE.get(session_id, {})
    skills      = sess.get("skills", [])
    analysis    = sess.get("analysis", {})
    history     = sess.get("chat_history_companion", [])
    resume_text = sess.get("resume_text", "")

    skills_str = ", ".join(skills) if skills else "software development"
    gaps_str   = analysis.get("gap_analysis", "")

    system_prompt = f"""You are an expert AI Career Mentor and coach for software engineers.
The user's technical skills include: {skills_str}.
Key gaps identified: {gaps_str}
Provide concise, actionable career mentorship. Be encouraging, specific, and data-driven.
Keep responses under 150 words unless asked for detail."""

    messages = [{"role": "system", "content": system_prompt}]
    for turn in history[-8:]:
        messages.append({"role": "user",      "content": turn["user"]})
        messages.append({"role": "assistant", "content": turn["ai"]})
    messages.append({"role": "user", "content": user_msg})

    try:
        reply = _openrouter_chat(messages, timeout=45)
    except Exception as e:
        reply = f"Sorry, I encountered an error: {e}"

    history.append({"user": user_msg, "ai": reply})
    if session_id in SESSION_STORE:
        SESSION_STORE[session_id]["chat_history_companion"] = history

    return jsonify({"reply": reply})


# ── API: Get session data ─────────────────────────────────────────────────────

@app.route("/api/session/<session_id>", methods=["GET"])
def get_session(session_id):
    sess = SESSION_STORE.get(session_id)
    if not sess:
        return jsonify({"error": "Session not found"}), 404
    return jsonify({
        "skills":        sess.get("skills", []),
        "analysis":      sess.get("analysis", {}),
        "github":        sess.get("github_data", {}),
        "leetcode":      sess.get("leetcode_data", {}),
    })


# ── API: ElevenLabs Text-to-Speech ──────────────────────────────────────────

@app.route("/api/tts", methods=["POST"])
def text_to_speech():
    """
    Body: { text, mode }   (mode = 'interview' | 'companion')
    Returns: audio/mpeg binary stream.

    Frontend usage:
        const res  = await fetch('/api/tts', { method:'POST',
                         headers:{'Content-Type':'application/json'},
                         body: JSON.stringify({ text: aiReply, mode: 'interview' }) });
        const blob = await res.blob();
        const url  = URL.createObjectURL(blob);
        new Audio(url).play();
    """
    if ELEVENLABS_API_KEY == "YOUR_ELEVENLABS_API_KEY_HERE":
        return jsonify({"error": "ElevenLabs API key not configured. Set ELEVENLABS_API_KEY in app.py"}), 503

    data  = request.get_json()
    text  = (data.get("text") or "").strip()
    mode  = data.get("mode", "interview")

    if not text:
        return jsonify({"error": "No text provided"}), 400

    voice_id = (
        ELEVENLABS_VOICE_ID_INTERVIEW if mode == "interview"
        else ELEVENLABS_VOICE_ID_COMPANION
    )

    url = ELEVENLABS_TTS_URL.format(voice_id=voice_id)
    try:
        resp = requests.post(
            url,
            headers={
                "xi-api-key": ELEVENLABS_API_KEY,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            },
            json={
                "text": text,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
            },
            timeout=30,
        )
        resp.raise_for_status()
    except requests.HTTPError as e:
        # Log the full ElevenLabs error body for debugging
        try:
            err_body = resp.json()
        except Exception:
            err_body = resp.text
        print(f"[ElevenLabs TTS Error] {e} | Body: {err_body}")
        return jsonify({"error": f"ElevenLabs TTS error: {e}", "detail": str(err_body)}), 502
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return Response(resp.content, mimetype="audio/mpeg")


# ── API: ElevenLabs Speech-to-Text ───────────────────────────────────────────

@app.route("/api/stt", methods=["POST"])
def speech_to_text():
    """
    Accepts multipart/form-data with field 'audio' (webm/mp4/wav blob).
    Returns: { text }  — the transcribed user speech.

    Frontend usage (MediaRecorder):
        const formData = new FormData();
        formData.append('audio', audioBlob, 'recording.webm');
        const res  = await fetch('/api/stt', { method:'POST', body: formData });
        const data = await res.json();
        // data.text  → transcribed text → send to /api/interview/chat or /api/companion/chat
    """
    if ELEVENLABS_API_KEY == "YOUR_ELEVENLABS_API_KEY_HERE":
        return jsonify({"error": "ElevenLabs API key not configured. Set ELEVENLABS_API_KEY in app.py"}), 503

    audio_file = request.files.get("audio")
    if not audio_file:
        return jsonify({"error": "No audio file provided"}), 400

    try:
        resp = requests.post(
            ELEVENLABS_STT_URL,
            headers={"xi-api-key": ELEVENLABS_API_KEY},
            files={"file": (audio_file.filename or "recording.webm", audio_file.stream, audio_file.mimetype or "audio/webm")},
            data={"model_id": "scribe_v1"},
            timeout=30,
        )
        resp.raise_for_status()
        result = resp.json()
        transcribed_text = result.get("text", "").strip()
        return jsonify({"text": transcribed_text})
    except requests.HTTPError as e:
        return jsonify({"error": f"ElevenLabs STT error: {e}"}), 502
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Run ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 55)
    print("  CareerAssistant AI Backend")
    print("  http://localhost:5000")
    print("=" * 55)
    app.run(host="0.0.0.0", port=5000, debug=True)
