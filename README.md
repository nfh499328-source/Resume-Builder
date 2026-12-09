# Resume Builder
This project uses python 3.14.0

Install the Python dependencies and the WordNet corpus used for lemmatization:

```powershell
python -m pip install -r requirements.txt
python -m nltk.downloader wordnet
python -m playwright install chromium
```

Start the local resume builder server:

```powershell
python main.py
```

Open `http://127.0.0.1:5000` to name and create a resume, or use the tailoring page
to select a saved resume and tailor it to a job posting. Saved resumes are stored as JSON
files in `saved_resumes/` and are excluded from version control. The server listens
on the local computer only by default.

