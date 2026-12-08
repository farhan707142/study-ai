import io
import os
import re
import json
import textwrap
from datetime import datetime

import streamlit as st
import pandas as pd
import fitz
import matplotlib.pyplot as plt
import networkx as nx
from groq import Groq
from gtts import gTTS
from pptx import Presentation
from pptx.util import Inches, Pt
from docx import Document

st.set_page_config(page_title="StudyMate AI", page_icon="📚", layout="wide")
st.title("📚 StudyMate AI")
st.caption("Upload a PDF and turn it into explanations, revision material, and presentations.")

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "model="openai/gpt-oss-120b"")

def get_client():
    key = st.session_state.get("groq_key") or os.getenv("GROQ_API_KEY")
    if not key:
        return None
    return Groq(api_key=key)

def ask_groq(prompt, system="You are a careful, helpful study assistant.", temperature=0.3):
    client = get_client()
    if client is None:
        raise RuntimeError("Add your Groq API key in the sidebar or set GROQ_API_KEY.")
    model = st.session_state.get("model", DEFAULT_MODEL)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
    )
    return response.choices[0].message.content or ""

def extract_pdf(uploaded_file):
    doc = fitz.open(stream=uploaded_file.getvalue(), filetype="pdf")
    pages = []
    for i, page in enumerate(doc):
        txt = page.get_text("text")
        if txt.strip():
            pages.append(f"[Page {i+1}]\n{txt}")
    return "\n\n".join(pages), len(doc)

def require_pdf():
    if not st.session_state.get("pdf_text"):
        st.warning("Upload a text-based PDF first. Scanned PDFs need OCR before their text can be used.")
        return False
    return True

def split_text(text, max_chars=12000):
    return [text[i:i+max_chars] for i in range(0, len(text), max_chars)] or [""]

def make_docx(title, body):
    doc = Document()
    doc.add_heading(title, 0)
    for line in body.splitlines():
        if line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.strip():
            doc.add_paragraph(line)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()

def make_pptx(title, content):
    prs = Presentation()
    slides = [s.strip() for s in re.split(r"\n(?=##? )", content) if s.strip()]
    if not slides:
        slides = [content]
    for idx, chunk in enumerate(slides[:15]):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        heading = chunk.splitlines()[0].lstrip("# ").strip()[:100] or f"Slide {idx+1}"
        slide.shapes.title.text = heading
        body = "\n".join(chunk.splitlines()[1:]).strip()
        tf = slide.placeholders[1].text_frame
        tf.text = body[:2500] if body else " "
        for p in tf.paragraphs:
            p.font.size = Pt(20)
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()

def mindmap_png(text):
    # Extract a simple hierarchy from generated Markdown bullets.
    graph = nx.DiGraph()
    root = "Main topic"
    graph.add_node(root)
    parent = root
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        item = re.sub(r"^[-*#\\d. ]+", "", stripped).strip()
        if not item:
            continue
        graph.add_node(item)
        graph.add_edge(parent, item)
        if stripped.startswith("##"):
            parent = item
        elif stripped.startswith("#"):
            parent = item
    fig, ax = plt.subplots(figsize=(12, 8))
    pos = nx.spring_layout(graph, seed=7)
    nx.draw_networkx(graph, pos, ax=ax, node_size=2200, font_size=8, arrows=True)
    ax.axis("off")
    out = io.BytesIO()
    fig.tight_layout()
    fig.savefig(out, format="png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out.getvalue()

def parse_table(text):
    lines = [x.strip() for x in text.splitlines() if x.strip().startswith("|")]
    if len(lines) < 2:
        return None
    rows = [[c.strip() for c in line.strip("|").split("|")] for line in lines]
    rows = [r for r in rows if not all(re.fullmatch(r":?-{3,}:?", c or "-") for c in r)]
    if len(rows) < 2:
        return None
    width = len(rows[0])
    rows = [r[:width] + [""] * max(0, width-len(r)) for r in rows]
    return pd.DataFrame(rows[1:], columns=rows[0])

# Sidebar configuration
with st.sidebar:
    st.header("⚙️ Settings")
    st.text_input("Groq API key", type="password", key="groq_key", help="Used only for this app session. Do not commit it to GitHub.")
    st.text_input("Groq model", value=DEFAULT_MODEL, key="model")
    st.caption("You can also set GROQ_API_KEY and GROQ_MODEL as environment variables.")

uploaded = st.file_uploader("Upload your study PDF", type=["pdf"])
if uploaded:
    try:
        pdf_text, page_count = extract_pdf(uploaded)
        st.session_state.pdf_text = pdf_text
        st.session_state.pdf_name = uploaded.name
        st.success(f"Loaded {uploaded.name} ({page_count} pages, {len(pdf_text):,} extracted characters).")
        if not pdf_text.strip():
            st.warning("No selectable text was found. This may be a scanned PDF; run OCR first.")
    except Exception as e:
        st.error(f"Could not read this PDF: {e}")

if st.session_state.get("pdf_text"):
    with st.expander("Preview extracted text"):
        st.text(st.session_state.pdf_text[:5000])

tabs = st.tabs([
    "💬 Chat with PDF", "🎧 Audio overview", "🎬 Video overview", "🧠 Mind map",
    "🃏 Flashcards", "📝 Quiz", "📖 Study guide", "📄 Reports",
    "🖼️ Infographic", "📊 Slide deck", "📋 Data table"
])

def run_action(label, prompt, system=None):
    if not require_pdf():
        return None
    with st.spinner(f"Creating {label.lower()}..."):
        try:
            chunks = split_text(st.session_state.pdf_text)
            # Keep prompts within practical context limits; ask for a focused output from the first relevant chunks.
            source = "\n\n".join(chunks[:3])
            return ask_groq(f"Use ONLY the source material below. If information is missing, say so.\n\nTASK: {prompt}\n\nSOURCE:\n{source}", system or "You are an expert teacher. Be accurate and student-friendly.")
        except Exception as e:
            st.error(f"{label} failed: {e}")
            return None

with tabs[0]:
    st.subheader("Ask questions about your PDF")
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    for item in st.session_state.chat_history:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
    question = st.chat_input("Ask a question about the uploaded PDF...")
    if question:
        if require_pdf():
            st.session_state.chat_history.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)
            answer = run_action("Answer", f"Answer this question clearly with relevant page references where available: {question}")
            if answer:
                st.session_state.chat_history.append({"role": "assistant", "content": answer})
                with st.chat_message("assistant"):
                    st.markdown(answer)

with tabs[1]:
    st.subheader("Audio overview")
    st.write("Creates a spoken MP3 summary using text-to-speech. Groq writes the overview; gTTS generates the voice.")
    if st.button("Generate audio overview", key="audio_btn"):
        result = run_action("Audio overview", "Create a 2-3 minute audio-friendly overview. Use natural spoken language, an introduction, key ideas, and a short recap. Avoid Markdown tables.")
        if result:
            st.session_state.audio_script = result
    if st.session_state.get("audio_script"):
        st.markdown(st.session_state.audio_script)
        language = st.selectbox("Voice language", ["en", "ur", "hi"], index=0)
        if st.button("Convert overview to MP3"):
            try:
                audio = io.BytesIO()
                gTTS(text=st.session_state.audio_script, lang=language).write_to_fp(audio)
                st.audio(audio.getvalue(), format="audio/mp3")
                st.download_button("Download MP3", audio.getvalue(), "audio_overview.mp3", "audio/mpeg")
            except Exception as e:
                st.error(f"Text-to-speech failed: {e}. Check your internet connection and language code.")

with tabs[2]:
    st.subheader("Video overview")
    st.write("Creates a video-ready narration and scene-by-scene storyboard. This MVP does not render an MP4.")
    if st.button("Create video overview", key="video_btn"):
        result = run_action("Video overview", "Create a 2-3 minute educational video plan. Format as 6-8 scenes. For each scene include: on-screen title, visual suggestion, narration, and approximate duration. End with a recap.")
        if result:
            st.session_state.video_script = result
    if st.session_state.get("video_script"):
        st.markdown(st.session_state.video_script)
        st.download_button("Download storyboard (.txt)", st.session_state.video_script, "video_storyboard.txt")

with tabs[3]:
    st.subheader("Mind map")
    if st.button("Generate mind map", key="mind_btn"):
        result = run_action("Mind map", "Create a hierarchical mind map in Markdown. Use one # main topic, ## branches, and - bullet subtopics. Keep labels concise.")
        if result:
            st.session_state.mindmap_text = result
    if st.session_state.get("mindmap_text"):
        st.markdown(st.session_state.mindmap_text)
        try:
            st.download_button("Download mind map image", mindmap_png(st.session_state.mindmap_text), "mind_map.png", "image/png")
        except Exception as e:
            st.info(f"Could not render mind map image: {e}")

with tabs[4]:
    st.subheader("Flashcards")
    count = st.slider("Number of flashcards", 5, 30, 10)
    if st.button("Generate flashcards", key="cards_btn"):
        result = run_action("Flashcards", f"Create exactly {count} flashcards from the PDF. Format each as 'Q: ...' then 'A: ...'. Keep answers concise.")
        if result:
            st.session_state.flashcards = result
    if st.session_state.get("flashcards"):
        st.markdown(st.session_state.flashcards)
        st.download_button("Download flashcards", st.session_state.flashcards, "flashcards.txt")

with tabs[5]:
    st.subheader("Practice quiz")
    qcount = st.slider("Number of quiz questions", 5, 20, 10)
    if st.button("Generate quiz", key="quiz_btn"):
        result = run_action("Quiz", f"Create exactly {qcount} multiple-choice questions based only on the PDF. Give four options (A-D), mark the correct answer, and explain why.")
        if result:
            st.session_state.quiz = result
    if st.session_state.get("quiz"):
        st.markdown(st.session_state.quiz)
        st.download_button("Download quiz", st.session_state.quiz, "quiz.txt")

with tabs[6]:
    st.subheader("Study guide")
    if st.button("Generate study guide", key="guide_btn"):
        result = run_action("Study guide", "Create a detailed student-friendly study guide with learning objectives, key terms, explanations, examples, common mistakes, and revision checklist.")
        if result:
            st.session_state.study_guide = result
    if st.session_state.get("study_guide"):
        st.markdown(st.session_state.study_guide)
        st.download_button("Download study guide (.docx)", make_docx("Study Guide", st.session_state.study_guide), "study_guide.docx")

with tabs[7]:
    st.subheader("Reports")
    if st.button("Generate report", key="report_btn"):
        result = run_action("Report", "Write a structured academic report with title, executive summary, introduction, main findings, conclusion, and references only if present in the source.")
        if result:
            st.session_state.report = result
    if st.session_state.get("report"):
        st.markdown(st.session_state.report)
        st.download_button("Download report (.docx)", make_docx("PDF Report", st.session_state.report), "study_report.docx")

with tabs[8]:
    st.subheader("Infographic")
    if st.button("Generate infographic content", key="info_btn"):
        result = run_action("Infographic", "Create concise infographic content: a strong title, 5-7 key facts, a simple process or comparison, and a takeaway. Use short bullets.")
        if result:
            st.session_state.infographic = result
    if st.session_state.get("infographic"):
        st.markdown(st.session_state.infographic)
        st.download_button("Download infographic content", st.session_state.infographic, "infographic.txt")

with tabs[9]:
    st.subheader("Slide deck")
    if st.button("Generate slide deck", key="slides_btn"):
        result = run_action("Slide deck", "Create 8-10 presentation slides in Markdown. Use each slide heading as ## Slide title and 3-5 concise bullets.")
        if result:
            st.session_state.slide_content = result
    if st.session_state.get("slide_content"):
        st.markdown(st.session_state.slide_content)
        st.download_button("Download PowerPoint (.pptx)", make_pptx("Study presentation", st.session_state.slide_content), "study_slides.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation")

with tabs[10]:
    st.subheader("Data table")
    if st.button("Extract data table", key="table_btn"):
        result = run_action("Data table", "Extract the important structured information into ONE Markdown table. Include a header row. If the source has no tabular data, create a table of key concepts and definitions. Return only the table.")
        if result:
            st.session_state.table_content = result
    if st.session_state.get("table_content"):
        df = parse_table(st.session_state.table_content)
        if df is not None:
            st.dataframe(df, use_container_width=True)
            st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"), "study_data.csv", "text/csv")
        else:
            st.markdown(st.session_state.table_content)

st.divider()
st.caption("Privacy: your API key is not saved by this app. PDF text is sent to Groq when you generate answers or study materials. Avoid uploading confidential documents.")
