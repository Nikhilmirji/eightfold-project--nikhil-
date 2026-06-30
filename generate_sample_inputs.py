import os
import json
import csv

def generate_csv():
    os.makedirs("sample_input", exist_ok=True)
    with open("sample_input/recruiter.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Candidate Name", "Email Address", "Phone Number", "Skills", "Location", "Certifications"])
        writer.writerow(["John Doe", "john.doe@gmail.com", "+1 415-555-2671", "Python, JavaScript, SQL", "San Francisco", "AWS Certified Developer"])

def generate_json():
    os.makedirs("sample_input", exist_ok=True)
    ats_data = {
        "candidate": {
            "personal_info": {
                "full_name": "Johnathan Doe",
                "contact": {
                    "email_addresses": ["john.doe@gmail.com", "jdoe@company.com"],
                    "phone_numbers": ["+1 (415) 555-2671"]
                },
                "address": {
                    "city": "San Francisco",
                    "state": "CA",
                    "country": "USA",
                    "formatted": "SF"
                }
            },
            "professional_info": {
                "skills": ["Python", "Django", "PostgreSQL", "Docker"],
                "certifications": ["AWS Certified Solution Architect"]
            },
            "education_history": [
                {
                    "school": "University of California, Berkeley",
                    "degree": "B.S.",
                    "major": "Computer Science",
                    "start_date": "2014-09",
                    "end_date": "2018-05"
                }
            ],
            "work_history": [
                {
                    "company": "Google LLC",
                    "title": "Software Engineer",
                    "location": "Mountain View, CA",
                    "start_date": "2018-06",
                    "end_date": "2021-12",
                    "description": "Built core backend services for Google Cloud Platform using Python."
                }
            ]
        }
    }
    with open("sample_input/ats.json", "w", encoding="utf-8") as f:
        json.dump(ats_data, f, indent=2)

def generate_pdf():
    os.makedirs("sample_input", exist_ok=True)
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    
    c = canvas.Canvas("sample_input/resume.pdf", pagesize=letter)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, 730, "John Doe")
    
    c.setFont("Helvetica", 10)
    c.drawString(50, 710, "john.doe@gmail.com | (415) 555-2671 | linkedin.com/in/johndoe | github.com/johndoe")
    
    # Divider line
    c.line(50, 700, 560, 700)
    
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 680, "Experience")
    
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, 660, "Software Engineer at Google, Jan 2018 - Dec 2021")
    c.setFont("Helvetica", 10)
    c.drawString(50, 645, "Designed and developed scalable microservices in Python and Go.")
    c.drawString(50, 630, "Improved platform efficiency by 20%.")
    
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, 605, "Software Engineering Intern at Amazon.com, May 2017 - Aug 2017")
    c.setFont("Helvetica", 10)
    c.drawString(50, 590, "Worked on ecommerce search indexing pipeline.")
    
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 550, "Education")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, 530, "B.S. in Computer Science from University of California, Berkeley, 2014 - 2018")
    
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 490, "Skills")
    c.setFont("Helvetica", 10)
    c.drawString(50, 470, "Python, Django, AWS, Kubernetes, Docker, SQL, JavaScript")
    
    c.save()

if __name__ == "__main__":
    generate_csv()
    generate_json()
    try:
        generate_pdf()
        print("Successfully generated all sample input files (CSV, JSON, PDF)")
    except Exception as e:
        print(f"Error generating PDF: {e}")
