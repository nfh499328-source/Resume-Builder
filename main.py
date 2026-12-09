import json
import re
from pathlib import Path
from flask import Flask, abort, current_app, redirect, render_template, request, url_for

from src.ResumeBuilder import ResumeBuilder


BASE_DIR = Path(__file__).resolve().parent
RESUMES_DIR = BASE_DIR / "saved_resumes"
RESUME_TEMPLATE = "tailored_resume_template.jinja"

#Personal information used in the resume
PERSONAL_FIELDS = [
    {"name": "name", "label": "Full name", "required": True},
    {"name": "address", "label": "Address"},
    {"name": "city", "label": "City"},
    {"name": "province", "label": "Province or state"},
    {"name": "postal_code", "label": "Postal code"},
    {"name": "phone#", "label": "Phone"},
    {"name": "email", "label": "Email"},
    {"name": "linkedin", "label": "LinkedIn"},
    {"name": "github", "label": "GitHub"},
    {"name": "website", "label": "Website"},
]

#Information used in resumes
ENTRY_GROUPS = [
    {
        "key": "education",
        "title": "Education",
        "singular": "education",
        "json_key": "education",
        "fields": [
            {"name": "location_name", "label": "School or institution"},
            {"name": "city", "label": "City"},
            {"name": "province", "label": "Province or state"},
            {"name": "graduation_date", "label": "Graduation date"},
            {"name": "degree_name", "label": "Degree or credential"},
            {"name": "stream", "label": "Program or field of study"},
            {"name": "country", "label": "Country"},
            {"name": "gpa", "label": "GPA"},
            {"name": "relevant_course_work", "label": "Relevant coursework (comma-separated)"},
            {"name": "awards", "label": "Awards (comma-separated)"},
        ],
    },
    {
        "key": "work",
        "title": "Work experience",
        "singular": "work experience",
        "json_key": "work experience",
        "fields": [
            {"name": "organization_name", "label": "Organization"},
            {"name": "position_title", "label": "Job title"},
            {"name": "city", "label": "City"},
            {"name": "province", "label": "Province or state"},
            {"name": "time_period", "label": "Dates"},
            {"name": "contributions", "label": "Contributions (one per line)", "multiline": True},
        ],
    },
    {
        "key": "volunteer",
        "title": "Volunteer experience",
        "singular": "volunteer role",
        "json_key": "volunteer experience",
        "fields": [
            {"name": "organization_name", "label": "Organization"},
            {"name": "role", "label": "Role"},
            {"name": "city", "label": "City"},
            {"name": "province", "label": "Province or state"},
            {"name": "time_period", "label": "Dates"},
            {"name": "contributions", "label": "Contributions (one per line)", "multiline": True},
        ],
    },
    {
        "key": "projects",
        "title": "Applied projects",
        "singular": "project",
        "json_key": "applied projects",
        "fields": [
            {"name": "project_name", "label": "Project name"},
            {"name": "role", "label": "Role"},
            {"name": "time_period", "label": "Dates"},
            {"name": "contributions", "label": "Contributions (one per line)", "multiline": True},
        ],
    },
]

SKILL_FIELDS = [
    {"name": "technical", "label": "Technical skills"},
    {"name": "language", "label": "Languages"},
    {"name": "Interests", "label": "Interests"},
]

app = Flask(__name__, template_folder=str(BASE_DIR / "web_templates"))
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


def _comma_separated_items(value):
    return [item.strip() for item in value.replace("\n", ",").split(",") if item.strip()]


def _available_resume_stem(resume_name):
    """Checks if this resume name is available, returns a valid candidate resume name"""
    stem = INVALID_FILENAME_CHARS.sub("_", resume_name).strip(" .")
    if not stem:
        stem = "Resume"
    if stem.split(".", 1)[0].upper() in WINDOWS_RESERVED_NAMES:
        stem = f"{stem} Resume"

    candidate = stem
    suffix = 2
    #Add 1 to suffix until a valid candidate name is available
    while (RESUMES_DIR / f"{candidate}.json").exists():
        candidate = f"{stem} ({suffix})"
        suffix += 1
    return candidate


def _entry_counts(form):
    """Counts given form entries to see how many were submitted for each section"""
    counts = {}
    for group in ENTRY_GROUPS:
        counts[group["key"]] = max(
            (
                len(form.getlist(f"{group['key']}_{field['name']}"))
                for field in group["fields"]
            ),
            default=1,
        )
    return {key: max(count, 1) for key, count in counts.items()}


def _resume_from_form(form):
    """Extracts resume information from user submitted form"""

    resume_name = form.get("resume_name", "").strip()
    if not resume_name:
        raise ValueError("Please enter a name for this resume.")

    personal_info = {
        field["name"]: form.get(f"personal_{field['name']}", "").strip()
        for field in PERSONAL_FIELDS
    }
    if not personal_info["name"]:
        raise ValueError("Please enter your full name.")

    resume = {
        "resume_name": resume_name,
        "personal info": personal_info,
        "skills & interests": {
            field["name"]: _comma_separated_items(
                form.get(f"skills_{field['name']}", "")
            )
            for field in SKILL_FIELDS
        },
    }

    for group in ENTRY_GROUPS:
        field_names = [field["name"] for field in group["fields"]]
        submitted_values = {
            field_name: form.getlist(f"{group['key']}_{field_name}")
            for field_name in field_names
        }
        entry_count = max((len(values) for values in submitted_values.values()), default=0)
        if entry_count > 20:
            raise ValueError("Please limit each section to 20 entries.")

        entries = {}
        for index in range(entry_count):
            entry = {}
            for field_name in field_names:
                values = submitted_values[field_name]
                value = values[index].strip() if index < len(values) else ""
                if field_name == "contributions":
                    contributions = [
                        line.strip() for line in value.splitlines() if line.strip()
                    ]
                    entry["all_contributions"] = {
                        str(number): contribution
                        for number, contribution in enumerate(contributions, start=1)
                    }
                elif field_name in {"relevant_course_work", "awards"}:
                    entry[field_name] = _comma_separated_items(value)
                else:
                    entry[field_name] = value

            if any(entry.values()):
                entries[str(len(entries) + 1)] = entry

        resume[group["json_key"]] = entries

    return resume


def _saved_resumes():
    """
    Returns a list of resumes(dict) from the resume directoey
    """
    if not RESUMES_DIR.exists():
        return []

    resumes = []
    for path in sorted(RESUMES_DIR.glob("*.json")):
        try:
            with path.open("r", encoding="utf-8") as file:
                resume = json.load(file)
        except (OSError, json.JSONDecodeError) as error:
            current_app.logger.warning("Skipping unreadable saved resume %s: %s", path.name, error)
            continue

        name = (
            resume.get("resume_name")
            or resume.get("personal info", {}).get("name")
            or "Unnamed resume"
        )
        resumes.append({"id": path.stem, "name": name})
    return resumes


def _resume_path(resume_name):
    """Returns path to resume stored in resume folder"""
    if not resume_name or Path(resume_name).name != resume_name:
        abort(404)

    path = RESUMES_DIR / f"{resume_name}.json"
    if not path.is_file():
        abort(404)
    return path


@app.route("/", methods=["GET", "POST"])
def home():
    error = None
    form_values = request.form
    if request.method == "POST":
        try:
            resume = _resume_from_form(request.form)
            RESUMES_DIR.mkdir(parents=True, exist_ok=True)
            resume_id = _available_resume_stem(resume["resume_name"])
            resume_path = RESUMES_DIR / f"{resume_id}.json"
            with resume_path.open("x", encoding="utf-8") as file:
                json.dump(resume, file, ensure_ascii=False, indent=2)
            return redirect(url_for("tailor_page", resume_id=resume_id))
        except ValueError as exception:
            error = str(exception)
        except OSError:
            current_app.logger.exception("Unable to save submitted resume.")
            error = "The resume could not be saved. Check that the server can write to its data folder."

    return render_template(
        "home.html",
        personal_fields=PERSONAL_FIELDS,
        entry_groups=ENTRY_GROUPS,
        skill_fields=SKILL_FIELDS,
        entry_counts=_entry_counts(form_values),
        form_values=form_values,
        error=error,
    )


@app.route("/tailor", methods=["GET", "POST"])
def tailor_page():
    resumes = _saved_resumes()
    selected_id = request.args.get("resume_id", "")
    error = None
    job_posting = ""

    if request.method == "POST":
        selected_id = request.form.get("resume_id", "")
        job_posting = request.form.get("job_posting", "").strip()
        if not selected_id:
            error = "Select a saved resume before tailoring."
        elif not job_posting:
            error = "Paste a job posting before tailoring the resume."
        else:
            resume_path = _resume_path(selected_id)
            try:
                builder = ResumeBuilder(str(resume_path), RESUME_TEMPLATE)
                builder.tailor(job_posting)
  
            except json.JSONDecodeError:
                current_app.logger.exception("A saved resume contains invalid JSON.")
                error = "The selected saved resume is invalid. Save it again from the home page."
            except LookupError:
                current_app.logger.exception("Required language data is unavailable.")
                error = "Resume tailoring could not run because required language data is missing. Install the WordNet corpus as described in the README."
            else:
                return render_template("tailored_result.html", resume_html=builder.html)

    return render_template(
        "tailor.html",
        resumes=resumes,
        selected_id=selected_id,
        job_posting=job_posting,
        error=error,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
