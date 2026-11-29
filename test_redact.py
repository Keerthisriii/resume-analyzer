from extract import extract_text
from analyzer import redact_contact

text = extract_text("sample_resume.pdf")
print(redact_contact(text)[:700])