#!/usr/bin/env python3
"""
=============================================================================
  RESUME ANALYZER CLI
  Extracts text from a PDF resume and generates via OpenRouter LLM:
    • Role-specific technical interview questions
    • HR / behavioral interview questions
    • Weakness & skill-gap analysis
    • Personalized improvement roadmap (beginner → advanced)

  Usage:
      python resume_analyzer.py path/to/resume.pdf
      python resume_analyzer.py path/to/resume.pdf --save        # saves .md file

  Requirements:
      pip install pdfplumber openai
      export OPENROUTER_API_KEY="sk-or-..."
=============================================================================
"""

import os
import re
import sys
import argparse
import textwrap
from datetime import datetime
from pathlib import Path

import pdfplumber
from openai import OpenAI, APIConnectionError, APIStatusError, APITimeoutError


# ─────────────────────────────────────────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────────────────────────────────────────

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
MODEL               = "openai/gpt-4o-mini"       # change to any OpenRouter model
MAX_RESUME_CHARS    = 12_000                      # trim very long resumes
API_TIMEOUT_SEC     = 90

# 🔑 Paste your OpenRouter API key here
OPENROUTER_API_KEY  = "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"


# ─────────────────────────────────────────────────────────────────────────────
#  STEP 1 — PDF TEXT EXTRACTION
# ─────────────────────────────────────────────────────────────────────────────

def extract_text(pdf_path: str) -> str:
    """
    Extract clean text from a (possibly multi-page) PDF resume.

    Uses pdfplumber for layout-aware extraction.
    Returns the cleaned text string.
    Raises FileNotFoundError, ValueError on bad input.
    """
    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {pdf_path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a .pdf file, got: {path.suffix}")

    pages_text = []

    with pdfplumber.open(str(path)) as pdf:
        total_pages = len(pdf.pages)
        if total_pages == 0:
            raise ValueError("The PDF has no pages.")

        for i, page in enumerate(pdf.pages, start=1):
            raw = page.extract_text()
            if raw:
                pages_text.append(raw)

    if not pages_text:
        raise ValueError(
            "No readable text found in the PDF. "
            "It may be a scanned image-only PDF. "
            "Try converting it with OCR first (e.g. Adobe Acrobat, tesseract)."
        )

    # Join pages, collapse excessive blank lines, strip trailing spaces
    full_text = "\n\n--- Page Break ---\n\n".join(pages_text)
    full_text = re.sub(r"[ \t]+", " ", full_text)          # collapse horizontal whitespace
    full_text = re.sub(r"\n{3,}", "\n\n", full_text)       # max 2 consecutive newlines
    full_text = full_text.strip()

    # Truncate very long resumes to avoid token overflow
    if len(full_text) > MAX_RESUME_CHARS:
        full_text = full_text[:MAX_RESUME_CHARS] + "\n\n[... resume truncated for length ...]"

    return full_text


# ─────────────────────────────────────────────────────────────────────────────
#  STEP 2 — LLM CALL VIA OPENROUTER
# ─────────────────────────────────────────────────────────────────────────────

def build_prompt(resume_text: str) -> str:
    """Build the structured system + user prompt sent to the LLM."""
    return f"""You are a Senior Technical Interviewer and Career Coach with 15+ years of experience evaluating software engineers, data scientists, and tech professionals.

You have been given a candidate's resume. Your job is to produce a detailed, structured analysis report with FOUR sections exactly as described below.

---

RESUME CONTENT:
\"\"\"
{resume_text}
\"\"\"

---

Produce the following report. Use clear Markdown headings and bullet points.

## 1. TECHNICAL INTERVIEW QUESTIONS (10–15 questions)
Generate role-specific technical questions based on the skills, tools, projects, and experience found in the resume.
- Each question should target something explicitly mentioned in the resume.
- Include questions at varying difficulty: beginner, intermediate, advanced.
- Format: numbered list.

## 2. HR / BEHAVIORAL INTERVIEW QUESTIONS (5–10 questions)
Generate behavioral questions based on the candidate's work history, roles, and experiences.
- Use the STAR format context (Situation, Task, Action, Result) as a guide.
- Focus on leadership, teamwork, conflict, growth, and decision-making.
- Format: numbered list.

## 3. WEAKNESS & SKILL GAP ANALYSIS
Based on the resume, identify:
- Missing or underrepresented skills for their apparent target role.
- Technologies or concepts they seem to lack depth in.
- Any red flags (gaps in employment, vague descriptions, missing metrics).
- Format: bullet points grouped by category.

## 4. PERSONALIZED IMPROVEMENT ROADMAP
Create a clear 3-stage improvement plan:

### Beginner Level (Month 1–2)
- Foundational gaps to address first.

### Intermediate Level (Month 3–4)
- Skills to deepen and projects to build.

### Advanced Level (Month 5–6)
- Specialization, certifications, or portfolio enhancements.

Be specific. Reference the actual technologies and roles visible in the resume. Do not be generic.
"""


def call_llm(resume_text: str, api_key: str) -> str:
    """
    Send the resume to the OpenRouter API and return the LLM's response.

    Raises:
        APIConnectionError  — network issue
        APITimeoutError     — request took too long
        APIStatusError      — bad API key, quota exceeded, model not found, etc.
    """
    client = OpenAI(
        api_key=api_key,
        base_url=OPENROUTER_BASE_URL,
        timeout=API_TIMEOUT_SEC,
    )

    prompt = build_prompt(resume_text)

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise, structured technical interviewer and career coach. "
                    "Always respond in clean Markdown with the exact sections requested. "
                    "Never skip a section. Be specific and reference the resume directly."
                    "Never answer out of interview topic"
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=0.7,
    )

    return response.choices[0].message.content


# ─────────────────────────────────────────────────────────────────────────────
#  STEP 3 — OUTPUT FORMATTING
# ─────────────────────────────────────────────────────────────────────────────

TERMINAL_WIDTH = 80

def _divider(char: str = "─", width: int = TERMINAL_WIDTH) -> str:
    return char * width

def _header(title: str) -> str:
    pad = (TERMINAL_WIDTH - len(title) - 2) // 2
    return f"\n{'═' * TERMINAL_WIDTH}\n{' ' * pad} {title}\n{'═' * TERMINAL_WIDTH}"


def format_output(llm_response: str, pdf_path: str) -> str:
    """
    Format the LLM's Markdown response for clean terminal display.
    Returns the full formatted string (used for both print and save).
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    filename  = Path(pdf_path).name

    lines = [
        _header("RESUME ANALYSIS REPORT"),
        f"  File      : {filename}",
        f"  Model     : {MODEL}",
        f"  Generated : {timestamp}",
        _divider(),
        "",
    ]

    # Process LLM markdown line by line for clean terminal rendering
    for line in llm_response.splitlines():
        stripped = line.strip()

        if stripped.startswith("## "):
            # Section heading
            title = stripped[3:]
            lines.append(f"\n{_divider('─')}")
            lines.append(f"  {title.upper()}")
            lines.append(_divider('─'))

        elif stripped.startswith("### "):
            # Sub-heading
            lines.append(f"\n  ▸ {stripped[4:]}")
            lines.append(f"  {'·' * 40}")

        elif stripped.startswith(("- ", "* ")):
            # Bullet point — wrap long lines
            content = stripped[2:]
            wrapped = textwrap.wrap(content, width=TERMINAL_WIDTH - 8)
            for i, wline in enumerate(wrapped):
                prefix = "    •" if i == 0 else "     "
                lines.append(f"{prefix} {wline}")

        elif re.match(r"^\d+\.", stripped):
            # Numbered list item — wrap long lines
            match  = re.match(r"^(\d+\.)\s*(.*)", stripped)
            number = match.group(1)
            content = match.group(2)
            wrapped = textwrap.wrap(content, width=TERMINAL_WIDTH - 10)
            for i, wline in enumerate(wrapped):
                prefix = f"    {number}" if i == 0 else " " * (4 + len(number))
                lines.append(f"{prefix} {wline}")

        elif stripped == "---":
            lines.append(_divider("·"))

        elif stripped == "":
            lines.append("")

        else:
            # Regular paragraph text — wrap at terminal width
            wrapped = textwrap.wrap(stripped, width=TERMINAL_WIDTH - 4)
            for wline in wrapped:
                lines.append(f"  {wline}")

    lines.append(f"\n{_divider('═')}\n")
    return "\n".join(lines)


def save_output(formatted_text: str, pdf_path: str) -> str:
    """
    Save the analysis as a .md file alongside the resume.
    Returns the saved file path.
    """
    stem      = Path(pdf_path).stem
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path  = Path(pdf_path).parent / f"{stem}_analysis_{timestamp}.md"

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(formatted_text)

    return str(out_path)


# ─────────────────────────────────────────────────────────────────────────────
#  CLI ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="resume_analyzer",
        description="Analyze a PDF resume and generate interview questions + roadmap.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        Examples:
          python resume_analyzer.py resume.pdf
          python resume_analyzer.py /home/user/docs/resume.pdf --save
          python resume_analyzer.py resume.pdf --model mistralai/mixtral-8x7b-instruct

        Environment variable required:
          export OPENROUTER_API_KEY="sk-or-your-key-here"
        """),
    )
    parser.add_argument("pdf",   help="Path to the resume PDF file.")
    parser.add_argument(
        "--save", action="store_true",
        help="Save the analysis as a .md file in the same directory as the PDF."
    )
    parser.add_argument(
        "--model", default=MODEL,
        help=f"OpenRouter model to use (default: {MODEL})."
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Allow overriding model via CLI flag
    global MODEL
    MODEL = args.model


    # ── API key (set at top of script) ────────────────────────────
    api_key = OPENROUTER_API_KEY.strip()
    if not api_key or api_key == "sk-or-your-key-here":
        print(
            "\n[ERROR] Please paste your real API key into the script.\n"
            "  Open resume_analyzer.py and update OPENROUTER_API_KEY\n"
            "  at the top of the file. Get a free key at:\n"
            "  https://openrouter.ai/keys\n"
        )
        sys.exit(1)

    # ── Step 1: Extract PDF text ──────────────────────────────────────────
    print(f"\n[1/3] Extracting text from: {args.pdf}")
    try:
        resume_text = extract_text(args.pdf)
    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"\n[ERROR] PDF processing failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected error reading PDF: {e}")
        sys.exit(1)

    word_count = len(resume_text.split())
    print(f"       ✓ Extracted {word_count} words from resume.")

    # ── Step 2: Call LLM ──────────────────────────────────────────────────
    print(f"[2/3] Sending to OpenRouter ({MODEL})... (this may take 20–60s)")
    try:
        llm_response = call_llm(resume_text, api_key)
    except APIConnectionError:
        print(
            "\n[ERROR] Could not connect to OpenRouter API.\n"
            "  Check your internet connection and try again."
        )
        sys.exit(1)
    except APITimeoutError:
        print(
            f"\n[ERROR] Request timed out after {API_TIMEOUT_SEC}s.\n"
            "  Try again, or use a faster model (e.g. openai/gpt-4o-mini)."
        )
        sys.exit(1)
    except APIStatusError as e:
        if e.status_code == 401:
            print("\n[ERROR] Invalid API key. Check your OPENROUTER_API_KEY.")
        elif e.status_code == 402:
            print("\n[ERROR] Insufficient credits on your OpenRouter account.")
        elif e.status_code == 404:
            print(f"\n[ERROR] Model '{MODEL}' not found on OpenRouter.")
        elif e.status_code == 429:
            print("\n[ERROR] Rate limited. Wait a moment and try again.")
        else:
            print(f"\n[ERROR] API error {e.status_code}: {e.message}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected API error: {e}")
        sys.exit(1)

    print("       ✓ Analysis received.")

    # ── Step 3: Format and display ────────────────────────────────────────
    print("[3/3] Formatting output...\n")
    formatted = format_output(llm_response, args.pdf)

    print(formatted)

    # ── Optional: Save to file ────────────────────────────────────────────
    if args.save:
        try:
            saved_path = save_output(formatted, args.pdf)
            print(f"[SAVED] Analysis written to: {saved_path}\n")
        except Exception as e:
            print(f"[WARNING] Could not save file: {e}")


if __name__ == "__main__":
    main()