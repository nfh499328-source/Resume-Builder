from src.ResumeBuilder import ResumeBuilder


def main():
    file_path = "example_resume.json"
    job_posting_file_path = "example_job_posting2.txt"

    resume_builder = ResumeBuilder(file_path, "tailored_resume_template.jinja",)
    with open("regular_output.html", "w", encoding="utf-8") as file:
        file.write(resume_builder.html)

    job_text = ""
    with open(job_posting_file_path, "r", encoding="utf-8") as file:
        job_text = file.read()
    with open("tailored_output.html", "w", encoding="utf-8") as file:
        resume_builder.tailor(job_text)
        file.write(resume_builder.html)

    print(resume_builder.get_page_length())
    return 0


if __name__ == "__main__":
    main()