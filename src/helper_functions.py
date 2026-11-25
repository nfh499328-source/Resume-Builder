import json
from pathlib import Path
from jinja2 import Environment, PackageLoader, select_autoescape

def extract_resume(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        resume_json = json.load(file)
    
    return resume_json


def create_html(template_name: str, data):
    env = Environment(
        loader=PackageLoader("src"),
        autoescape=select_autoescape()
    )
    template = env.get_template(template_name)
    return template.render(data=data)
    

