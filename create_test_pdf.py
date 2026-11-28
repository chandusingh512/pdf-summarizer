"""One-time script to create a test PDF for end-to-end testing."""

import pymupdf

doc = pymupdf.open()
page = doc.new_page()

lines = [
    "Artificial Intelligence in Healthcare: A Review",
    "",
    "Abstract: This paper reviews the current state of artificial intelligence",
    "applications in healthcare. AI has shown remarkable potential in diagnostics,",
    "drug discovery, and patient care optimization.",
    "",
    "Introduction: The healthcare industry is undergoing a digital transformation.",
    "Machine learning algorithms can now analyze medical images with accuracy",
    "comparable to experienced radiologists.",
    "",
    "Key Findings:",
    "1. AI diagnostic tools achieve 94% accuracy in detecting skin cancer.",
    "2. Drug discovery timelines reduced by 40% using AI molecular screening.",
    "3. Predictive analytics identifies at-risk patients with 85% accuracy.",
    "4. Chatbot triage systems reduced ER wait times by 25%.",
    "",
    "Conclusion: AI is poised to become integral to healthcare delivery.",
    "Challenges remain in data privacy, model interpretability, and regulation.",
]

tw = pymupdf.TextWriter(page.rect)
y = 72
for line in lines:
    if line:
        tw.append((72, y), line, fontsize=11)
    y += 18
tw.write_text(page)
doc.save("test.pdf")
doc.close()
print("test.pdf created")
