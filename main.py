from src.helper_functions import *
from jinja2 import Environment, PackageLoader, select_autoescape


def main():
    file_path = "example_resume.json"
    data = extract_resume(file_path)
    html = create_html("tailored_resume_template.jinja", data)
    with open("example_output.html", "w") as file:
        file.write(html)

    return 0

if __name__=="__main__":
    main()