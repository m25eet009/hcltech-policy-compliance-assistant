from pathlib import Path
from docx import Document
from fpdf import FPDF

DATA_DIR = Path("sample_policies")

def create_txt(filename: str, content: str):
    (DATA_DIR / filename).write_text(content.strip(), encoding="utf-8")

def create_docx(filename: str, lines: list[str]):
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    doc.save(DATA_DIR / filename)

def create_pdf(filename: str, lines: list[str]):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        pdf.multi_cell(pdf.epw, 7, line if line else " ", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(DATA_DIR / filename))

def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    create_txt("travel_policy_v1.txt", """
Title: Travel Expense Policy
Version: v1
Status: Superseded
Effective Date: 2024-01-15
Access Role: Employee

Section 1: Purpose
This policy governs domestic and international business travel reimbursements for full-time employees.

Section 2: Flight and Rail Bookings
Employees must book economy class tickets at least 7 days prior to departure through the corporate travel portal.

Section 3: Meal Per Diem
Daily meal reimbursement is capped at INR 1,500 per day for domestic travel with valid GST receipts.

Section 4: Claim Submission Timeline
Claims must be submitted within 30 days of trip completion. Late claims require VP Finance sign-off.
    """)
    create_pdf("travel_policy_v2.pdf", [
        "Title: Travel Expense Policy",
        "Version: v2",
        "Status: Approved",
        "Effective Date: 2026-01-01",
        "Access Role: Employee",
        "",
        "Section 1: Purpose",
        "This updated policy governs all domestic and international business travel expenses for employees and contractors.",
        "",
        "Section 2: Flight and Rail Bookings",
        "Employees must book economy class flights at least 14 days prior to departure using the approved corporate portal.",
        "",
        "Section 3: Meal Per Diem",
        "Daily meal reimbursement is capped at INR 2,200 per day for metro cities and INR 1,600 for non-metro cities. Itemized receipts are mandatory.",
        "",
        "Section 4: Claim Submission Timeline",
        "Claims must be submitted within 15 days of trip completion. Claims submitted after 15 days are automatically rejected unless a medical emergency is documented.",
    ])
    create_docx("remote_work_sop_v3.docx", [
        "Title: Remote and Hybrid Work SOP",
        "Version: v3",
        "Status: Approved",
        "Effective Date: 2026-03-01",
        "Access Role: Employee",
        "",
        "Section 1: Core Working Hours",
        "Hybrid employees must be reachable on Microsoft Teams between 10:30 AM and 4:30 PM IST on all working days.",
        "",
        "Section 2: Home Office Stipend",
        "Eligible full-time employees receive a one-time ergonomic equipment allowance of INR 15,000 upon completing probation.",
        "",
        "Section 3: Information Security",
        "Employees working remotely must connect exclusively via the corporate ZTNA VPN and must never store company files on personal USB drives.",
    ])
    create_txt("data_retention_policy_v1.txt", """
Title: Data Classification and Retention Policy
Version: v1
Status: Approved
Effective Date: 2025-06-10
Access Role: Employee

Section 1: Data Tiers
Enterprise data is classified into four tiers: Public, Internal, Confidential, and Restricted.

Section 2: Retention Schedules
Audit logs and compliance evidence must be retained in immutable storage for a minimum of 7 years. Customer support transcripts must be purged after 24 months.

Section 3: Incident Reporting
Any suspected unauthorized disclosure of Confidential or Restricted data must be reported to the SOC within 2 hours of detection.
    """)
    create_txt("hr_disciplinary_matrix_v2.txt", """
Title: HR Disciplinary and Severance Guidelines
Version: v2
Status: Approved
Effective Date: 2026-02-01
Access Role: HR

Section 1: Severance Calculation
Involuntary separation due to role redundancy entitles confirmed staff to 2 months of base salary plus accrued leave encashment.

Section 2: Gross Misconduct
Falsification of expense receipts or unauthorized sharing of Restricted internal documents results in immediate termination without severance.
    """)
    create_txt("vendor_onboarding_note.txt", """
Title: Vendor Security Onboarding Note
Effective Date: Unknown
Access Role: Employee

Section 1: Vendor Questionnaire
All third-party SaaS vendors processing internal metadata must complete the Vendor Risk Assessment Questionnaire before sandbox provisioning.
    """)
    print(f"Generated 6 synthetic policies in {DATA_DIR.resolve()}")

if __name__ == "__main__":
    main()
