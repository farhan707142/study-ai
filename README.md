# StudyMate AI — Chat with PDF & Study Toolkit

A beginner-friendly Streamlit app powered by the Groq API. Upload a text-based PDF and create:
- Chat with PDF
- Audio overview (MP3 using gTTS)
- Video overview (script + storyboard; does not render MP4)
- Mind map (Markdown hierarchy + downloadable PNG)
- Flashcards and multiple-choice quizzes
- Study guide and academic report (DOCX)
- Infographic content
- PowerPoint slide deck (PPTX)
- Structured data table (CSV)

## 1. Requirements
- Python 3.10 or newer
- A Groq API key from https://console.groq.com/keys
- Internet connection for Groq and gTTS

## 2. Run locally on Windows

Open Command Prompt in this project folder:

```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Paste your Groq API key in the app's sidebar. The key is used in the current app session only.

Optional environment variables:
```bash
set GROQ_API_KEY=your_key_here
set GROQ_MODEL=llama-3.3-70b-versatile
```

If the default model is unavailable to your account, choose a currently supported chat model in the sidebar or change `GROQ_MODEL`.

## 3. Deploy with GitHub + Streamlit Community Cloud
1. Create a new public or private GitHub repository.
2. Upload `app.py`, `requirements.txt`, and `README.md` (also upload `.gitignore`).
3. Open https://share.streamlit.io/ and sign in with GitHub.
4. Choose **Create app**, select your repository and branch, and set the main file to `app.py`.
5. Deploy. Open **App settings → Secrets** and add:
   ```toml
   GROQ_API_KEY = "your_groq_api_key"
   GROQ_MODEL = "llama-3.3-70b-versatile"
   ```
6. Save secrets and reboot the app if needed.

Never put your API key in `app.py`, GitHub, screenshots, or a committed `.env` file. If a key is accidentally published, revoke it and create a new one.

## 4. Important limitations
- Groq is used here for text generation. The audio feature uses gTTS for speech synthesis.
- The video feature creates a narration and storyboard, not a finished video file.
- Scanned/image-only PDFs need OCR; this starter app extracts selectable text.
- Very long PDFs are currently truncated to the first three text chunks for each generation request. Chat answers are not guaranteed to cite exact page numbers.
- This is a starter project, not a production retrieval system. Add chunk search/embeddings, authentication, rate limiting, and per-user storage before public use.

## 5. Troubleshooting
- **Missing API key:** enter it in the sidebar or configure `GROQ_API_KEY`.
- **Model error:** choose a currently supported Groq chat model in the sidebar.
- **PDF has no text:** OCR the PDF first, then upload the searchable PDF.
- **gTTS error:** check internet connectivity; try `en`, `ur`, or `hi`.
- **Dependency issue:** use Python 3.10+ and reinstall with `pip install -r requirements.txt`.
