import json
from pathlib import Path
from jinja2 import Environment, PackageLoader, select_autoescape
from playwright.sync_api import sync_playwright
import copy
class ResumeBuilder:

    def __init__(self, resume_file_path, template_name: str,):
        self.resume = self.extract_resume(resume_file_path)
        self.template = template_name
        self.html = self.create_html(self.template, self.resume)

    def extract_resume(self, file_path):
        with open(file_path, "r", encoding="utf-8") as file:
            resume_json = json.load(file)
        
        return resume_json


    def create_html(self, template_name: str, data):
        env = Environment(
            loader=PackageLoader("src"),
            autoescape=select_autoescape()
        )
        template = env.get_template(template_name)
        return template.render(data=data)
        
    def get_page_length(self) -> float:
        """
        Estimates page length from the rendered document's scroll height.
        """

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page()
                page.set_content(self.html, wait_until="load")
                scroll_height = page.evaluate(
                    "() => Math.max(document.body.scrollHeight, "
                    "document.documentElement.scrollHeight)"
                )
                print(scroll_height)
                return round(scroll_height / 749, 3)
            finally:
                browser.close()

    def tailor(self,  job_posting:str):
        """
        Replaces self.html with a newly created html page that fits in one page. 
        """
        new_resume = {}

        #Save personal information
        new_resume['personal info'] = self.resume['personal info']

        #Save best education
        for education in self.resume['education']:
            #Evaluate value of this education in comparison to job posting
            pass

        #Filter out less relevant work experience

        #Filter out less relevant volunteer experience

        #Filter out less relevant applied projects

        #Filter out less relevant skills and interests


        self.html = self.create_html(self.template, new_resume)
        
    
