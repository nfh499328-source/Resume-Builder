from collections import Counter
import math
import json
import re
from pathlib import Path
from jinja2 import Environment, PackageLoader
from nltk.stem import WordNetLemmatizer
from playwright.sync_api import sync_playwright
import copy
class ResumeBuilder:
    """
    Build and tailor an HTML resume from a stored resume JSON file.
    """
    
    def __init__(self, resume_file_path, template_name: str,):
        self.lemmatizer = WordNetLemmatizer()
        self.resume = self.extract_resume(resume_file_path)
        self.template = template_name
        self.html = self.create_html(self.template, self.resume)

    def extract_resume(self, file_path):
        """Extracts resume json data from given file path"""
        with open(file_path, "r", encoding="utf-8") as file:
            resume_json = json.load(file)
        
        return resume_json


    def create_html(self, template_name: str, data):

        env = Environment(
            loader=PackageLoader("src"),
            autoescape=True,
        )
        template = env.get_template(template_name)
        return template.render(data=data)
        
    def get_page_length(self) -> float:
        """
        Estimates html page length from the rendered document's scroll height.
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
                return round(scroll_height / 972, 3)
            finally:
                browser.close()

    def _term_counts(self, text: str) -> Counter[str]:
        """
        Turns given text into counted tokens
        """
        stop_words = {
            "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
            "in", "into", "is", "it", "of", "on", "or", "that", "the", "their",
            "this", "to", "with",
        }
        #Breaks given text into tokens
        tokens = re.findall(r"[a-z0-9]+(?:[+#][a-z0-9+#]*)*", text.lower())

        tokens = [
            self.lemmatizer.lemmatize(
                self.lemmatizer.lemmatize(token), pos="v"
            )
            for token in tokens
        ]

        #Remove stop words from tokens
        tokens = [token for token in tokens if token not in stop_words]

        #Count each term
        terms = Counter(tokens)

        #Add 2 word phrases
        terms.update(
            f"{left} {right}" for left, right in zip(tokens, tokens[1:])
        )

        return terms

    def score_string(self, string: str, job_posting_key_terms: str) -> float:
        """
        Scores text similarity to a job posting using TF-IDF cosine similarity.
        Args:
            string: Resume text to compare.
            job_posting: Job posting text to compare against.
        Returns:
            A similarity score from 0.0 (no shared terms) to 1.0 (identical terms).
        """
        string_terms = self._term_counts(string)
        posting_terms = self._term_counts(job_posting_key_terms)

        #Empty string or job posting
        if not string_terms or not posting_terms:
            return 0.0

        #Counts the frequency of a term appearing in given string and job_posting
        document_frequency = {
            term: int(term in string_terms) + int(term in posting_terms)
            for term in string_terms.keys() | posting_terms.keys()
        }

        def weighted_vector(terms: Counter[str]) -> dict[str, float]:
            """
            Applies TF-IDF style weighted dictionary to given terms. This gives repeated terms more weight but with diminishing returns
            """
            return {
                term: (1 + math.log(count))
                * (math.log(3 / (document_frequency[term] + 1)) + 1)
                for term, count in terms.items()
            }

        string_vector = weighted_vector(string_terms)
        posting_vector = weighted_vector(posting_terms)

        #Sets a term in string to a value of 0 if it doesn't exist in job posting. Increase weight of term by weight of that term in the job posting
        #Sum up all values to get the dot product of the string
        dot_product = sum(
            weight * posting_vector.get(term, 0.0)
            for term, weight in string_vector.items()
        )
        #Calculates norm of string and posting
        string_norm = math.sqrt(sum(weight ** 2 for weight in string_vector.values()))
        posting_norm = math.sqrt(sum(weight ** 2 for weight in posting_vector.values()))

        #Returns cosine similarity of the string and job posting
        return round(min(1.0, dot_product / (string_norm * posting_norm)), 6)

    @staticmethod
    def extract_key_info(job_posting: str) -> str:
        """
        Extracts role, responsibility, and qualification text from a job posting.
        Args:
            job_posting: entire job posting
        Returns:
            Text containing the most relevant information for resume matching.
        """
        relevant_sections = {
            "job description",
            "opportunities within the position",
            "the candidate could be tasked with the following responsibilities",
            "essential qualifications",
            "asset qualifications",
            "preferred field(s) of study",
            "language",
        }
        excluded_prefixes = (
            "preference will be given",
            "employment equity designated groups",
            "learn more about terms and conditions",
            "does this co-op position require security screening",
        )
        key_lines = []
        current_section = None

        for raw_line in job_posting.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            title_match = re.match(r"^position title\s*:\s*(.+)$", line, re.IGNORECASE)
            if title_match:
                key_lines.append(title_match.group(1).strip())
                continue

            heading = line.rstrip(":").strip().casefold()
            if heading in relevant_sections:
                current_section = heading
                continue

            if line.isupper() and line.endswith(":"):
                current_section = None
                continue

            if current_section not in relevant_sections:
                continue

            if line.startswith("**") or line.casefold().startswith(excluded_prefixes):
                continue

            key_lines.append(line)

        return "\n".join(key_lines) if key_lines else job_posting.strip()


    def tailor(self,  job_posting:str):
        """
        Replaces self.html with a newly created html page that fits in one page. 
        """
        tailored_resume = {}
        job_posting_key_terms = self.extract_key_info(job_posting)

        #Keep personal information
        tailored_resume['personal info'] = self.resume['personal info']

        #Keep most relevant education
        most_relevant_score = -1
        most_relevant_education = {}
        for education in self.resume['education'].values():
            #Evaluate value of this education in comparison to job posting
            
            score = self.score_string(json.dumps(education), job_posting_key_terms)
            if score > most_relevant_score:
                most_relevant_score = score
                most_relevant_education = education

        tailored_resume['education'] = {"1":most_relevant_education}

        #Get top 8 relevant skills
        tailored_resume['skills & interests'] = {}
        for category, values in self.resume["skills & interests"].items():
            top_skills = sorted(
                values,
                key=lambda value: self.score_string(value, job_posting_key_terms),
                reverse=True,
            )[:8]
            tailored_resume['skills & interests'][category] = top_skills

        #Score each experience/project
        tailored_resume['work experience'] = {}
        tailored_resume['volunteer experience'] = {}
        tailored_resume['applied projects'] = {}
        scores = {}
        categories = (
            "work experience",
            "volunteer experience",
            "applied projects",
        )
        for category in categories:
            scores[category] = {}
            for key, value in self.resume.get(category, {}).items():
                score = self.score_string(
                    json.dumps(value, ensure_ascii=False), job_posting_key_terms
                )
                scores[category][key] = (score, value)
        #Extract top 4 most relevant experiences
        ranked_entries = sorted(
            (
                (score, category, key, value)
                for category, entries in scores.items()
                for key, (score, value) in entries.items()
            ),
            key=lambda item: item[0],
            reverse=True,
        )[:4]

        for _, category, key, value in ranked_entries:
            tailored_resume[category][key] = copy.deepcopy(value)


        #Keep the 4 contributions most relevant to the job posting per entry
        for category in categories:
            for entry in tailored_resume[category].values():
                contributions = entry.get("all_contributions", {})
                entry["all_contributions"] = dict(
                    sorted(
                        contributions.items(),
                        key=lambda item: self.score_string(
                            str(item[1]), job_posting_key_terms
                        ),
                        reverse=True,
                    )[:4]
                )
        
        self.html = self.create_html(self.template, tailored_resume)
        
    
