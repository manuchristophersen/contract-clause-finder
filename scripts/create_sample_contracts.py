"""Generate the sample contract set used by the AI Contract Clause Finder.

Creates four fictional agreements (two PDF, two DOCX) in the ``contracts/`` folder.
The agreements deliberately differ in wording and coverage so that semantic search,
clause comparison and missing-clause detection can be demonstrated:

| Contract                         | Format | Clauses intentionally missing          |
|----------------------------------|--------|----------------------------------------|
| Master Services Agreement        | PDF    | none (covers all eight clause types)   |
| Mutual Non-Disclosure Agreement  | DOCX   | payment, renewal, indemnification, liability |
| Software License Agreement       | PDF    | dispute resolution                     |
| Consulting Agreement             | DOCX   | renewal, indemnification               |

All company names, people and figures are fictional.

Usage:
    python scripts/create_sample_contracts.py [output_dir]
"""

from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

# Each contract: title, parties line, effective date, and a list of pages.
# Each page is a list of (section heading, [paragraphs]).
CONTRACTS = [
    {
        "file": "Master_Services_Agreement_Northwind_Brightline.pdf",
        "title": "MASTER SERVICES AGREEMENT",
        "intro": (
            "This Master Services Agreement (the \"Agreement\") is entered into as of 15 January 2026 "
            "(the \"Effective Date\") by and between Northwind Analytics Ltd., a company registered in "
            "England and Wales (the \"Provider\"), and Brightline Retail Inc., a Delaware corporation "
            "(the \"Client\"). The Provider and the Client are each a \"Party\" and together the \"Parties\"."
        ),
        "pages": [
            [
                ("1. Scope of Services", [
                    "The Provider shall deliver data analytics, dashboard development and demand forecasting "
                    "services as described in one or more Statements of Work (each an \"SOW\") executed by both "
                    "Parties. Each SOW forms part of this Agreement. In the event of a conflict, the terms of this "
                    "Agreement prevail unless the SOW expressly states otherwise.",
                    "The Provider shall perform the Services with reasonable skill and care, in accordance with "
                    "good industry practice, and using appropriately qualified personnel.",
                ]),
                ("2. Fees and Payment Terms", [
                    "In consideration of the Services, the Client shall pay the fees set out in each SOW. Unless "
                    "otherwise agreed, the Provider shall invoice the Client monthly in arrears for Services "
                    "performed during the preceding month.",
                    "The Client shall pay each undisputed invoice within thirty (30) days of the invoice date. "
                    "Late payments shall accrue interest at the rate of one and a half percent (1.5%) per month "
                    "on the outstanding amount until paid in full. All fees are exclusive of value added tax and "
                    "other applicable sales taxes, which shall be paid by the Client.",
                    "If the Client disputes any invoice in good faith, it shall notify the Provider in writing "
                    "within ten (10) days of receipt, and the Parties shall work together to resolve the dispute "
                    "promptly. The Provider may suspend the Services if any undisputed amount remains unpaid for "
                    "more than sixty (60) days after its due date.",
                ]),
                ("3. Term and Renewal", [
                    "This Agreement commences on the Effective Date and continues for an initial term of two (2) "
                    "years (the \"Initial Term\"). Thereafter, this Agreement shall automatically renew for "
                    "successive renewal periods of twelve (12) months each (each a \"Renewal Term\"), unless "
                    "either Party gives written notice of non-renewal at least sixty (60) days before the end of "
                    "the then-current term.",
                    "The fees for any Renewal Term may be increased by the Provider by no more than the annual "
                    "change in the UK Consumer Price Index, upon thirty (30) days prior written notice.",
                ]),
            ],
            [
                ("4. Confidentiality", [
                    "Each Party (the \"Receiving Party\") shall keep confidential all non-public business, "
                    "technical and financial information disclosed by the other Party (the \"Disclosing Party\") "
                    "that is marked or reasonably understood to be confidential (\"Confidential Information\"). "
                    "The Receiving Party shall use Confidential Information solely to perform its obligations "
                    "under this Agreement and shall not disclose it to any third party except to its employees "
                    "and subcontractors who need to know it and are bound by equivalent obligations.",
                    "These obligations do not apply to information that is or becomes publicly available "
                    "through no fault of the Receiving Party, was lawfully known to the Receiving Party before "
                    "disclosure, or is required to be disclosed by law or court order. The confidentiality "
                    "obligations survive for five (5) years after termination or expiry of this Agreement.",
                ]),
                ("5. Intellectual Property Rights", [
                    "Each Party retains ownership of all intellectual property rights it owned before the "
                    "Effective Date or develops independently of this Agreement (\"Background IP\"). The Provider "
                    "retains all rights in its proprietary analytics platform, models, tools and know-how.",
                    "Upon full payment of the applicable fees, all intellectual property rights in the "
                    "deliverables created specifically for the Client under an SOW (\"Deliverables\") shall vest "
                    "in the Client. The Provider grants the Client a non-exclusive, perpetual, royalty-free "
                    "licence to use any Provider Background IP incorporated into the Deliverables solely for "
                    "the Client's internal business purposes.",
                ]),
                ("6. Indemnification", [
                    "The Provider shall defend, indemnify and hold harmless the Client from and against any "
                    "losses, damages, costs and expenses (including reasonable legal fees) arising from any "
                    "third-party claim that the Deliverables infringe any patent, copyright or trade secret.",
                    "The Client shall defend, indemnify and hold harmless the Provider from any third-party "
                    "claim arising from data, materials or instructions supplied by the Client. The indemnified "
                    "Party shall give prompt written notice of the claim, allow the indemnifying Party sole "
                    "control of the defence, and provide reasonable cooperation.",
                ]),
            ],
            [
                ("7. Limitation of Liability", [
                    "Neither Party shall be liable to the other for any indirect, incidental, special or "
                    "consequential damages, or for any loss of profits, revenue, goodwill or data, however "
                    "arising, even if advised of the possibility of such damages.",
                    "Except for liability arising from a Party's indemnification obligations, breach of "
                    "confidentiality, fraud, or death or personal injury caused by negligence, each Party's "
                    "total aggregate liability under this Agreement shall not exceed the total fees paid or "
                    "payable by the Client in the twelve (12) months preceding the event giving rise to the claim.",
                ]),
                ("8. Termination", [
                    "Either Party may terminate this Agreement with immediate effect by written notice if the "
                    "other Party commits a material breach and fails to remedy that breach within thirty (30) "
                    "days after receiving written notice describing it, or if the other Party becomes insolvent "
                    "or enters into any arrangement with its creditors.",
                    "The Client may terminate this Agreement for convenience on ninety (90) days prior written "
                    "notice. On termination, the Client shall pay for all Services performed up to the "
                    "termination date, and each Party shall return or destroy the other Party's Confidential "
                    "Information. Sections 4, 5, 6, 7 and 9 survive termination.",
                ]),
                ("9. Governing Law and Dispute Resolution", [
                    "This Agreement is governed by the laws of England and Wales. Any dispute arising out of or "
                    "in connection with this Agreement shall first be referred to the Parties' senior executives, "
                    "who shall negotiate in good faith for a period of thirty (30) days.",
                    "If the dispute is not resolved through negotiation, it shall be finally resolved by "
                    "arbitration under the Rules of Arbitration of the International Chamber of Commerce by a "
                    "sole arbitrator. The seat of arbitration shall be London and the language shall be English. "
                    "Nothing in this clause prevents a Party from seeking urgent injunctive relief from a court.",
                ]),
                ("10. General", [
                    "This Agreement, together with all SOWs, constitutes the entire agreement between the "
                    "Parties. Any amendment must be in writing and signed by both Parties. Neither Party may "
                    "assign this Agreement without the prior written consent of the other Party.",
                    "Signed for and on behalf of Northwind Analytics Ltd.: Eleanor Marsh, Chief Executive Officer. "
                    "Signed for and on behalf of Brightline Retail Inc.: Daniel Okafor, VP Procurement.",
                ]),
            ],
        ],
    },
    {
        "file": "Mutual_NDA_Helix_Orbital.docx",
        "title": "MUTUAL NON-DISCLOSURE AGREEMENT",
        "intro": (
            "This Mutual Non-Disclosure Agreement (the \"Agreement\") is made on 3 March 2026 between Helix "
            "Biotech Corporation, a New York corporation (\"Helix\"), and Orbital Data Systems LLC, a "
            "California limited liability company (\"Orbital\"). Helix and Orbital wish to explore a possible "
            "collaboration on laboratory data platforms (the \"Purpose\") and, in doing so, may exchange "
            "proprietary information."
        ),
        "pages": [
            [
                ("1. Definition of Proprietary Information", [
                    "\"Proprietary Information\" means any information, in any form, disclosed by one party (the "
                    "\"Discloser\") to the other party (the \"Recipient\") in connection with the Purpose, "
                    "including research data, formulas, source code, product roadmaps, customer lists, pricing "
                    "and business plans, whether or not marked as proprietary.",
                    "Proprietary Information does not include information that the Recipient can demonstrate: "
                    "(a) was publicly known at the time of disclosure; (b) became publicly known through no "
                    "wrongful act of the Recipient; (c) was rightfully received from a third party without a "
                    "duty of secrecy; or (d) was independently developed without use of the Discloser's "
                    "Proprietary Information.",
                ]),
                ("2. Obligations of Non-Disclosure and Non-Use", [
                    "The Recipient shall hold the Discloser's Proprietary Information in strict secrecy, shall "
                    "protect it using at least the same degree of care it uses for its own secret information "
                    "(and never less than reasonable care), and shall not use it for any purpose other than the "
                    "Purpose.",
                    "The Recipient may disclose Proprietary Information only to its directors, employees and "
                    "professional advisers who need to know it for the Purpose and who are bound by written "
                    "secrecy obligations no less protective than this Agreement. If the Recipient is compelled "
                    "by law to disclose Proprietary Information, it shall give the Discloser prompt notice so "
                    "that the Discloser may seek a protective order.",
                ]),
            ],
            [
                ("3. Ownership; No Licence", [
                    "All Proprietary Information remains the property of the Discloser. Nothing in this Agreement "
                    "grants the Recipient any licence or right under any patent, copyright, trade secret, "
                    "trademark or other intellectual property right of the Discloser, except the limited right "
                    "to use the Proprietary Information for the Purpose.",
                    "The Recipient shall not reverse engineer, decompile or analyse the composition of any "
                    "prototype, sample or software provided by the Discloser.",
                ]),
                ("4. Term and Termination", [
                    "This Agreement takes effect on the date written above and remains in force for two (2) "
                    "years, unless terminated earlier. Either party may end this Agreement at any time by giving "
                    "thirty (30) days' written notice to the other party.",
                    "Upon termination or upon the Discloser's written request, the Recipient shall promptly "
                    "return or destroy all documents and materials containing the Discloser's Proprietary "
                    "Information and certify such destruction in writing. The Recipient's secrecy obligations "
                    "survive for three (3) years after the end of this Agreement.",
                ]),
            ],
            [
                ("5. Remedies", [
                    "Each party acknowledges that unauthorised use or disclosure of Proprietary Information may "
                    "cause irreparable harm for which monetary damages would be an inadequate remedy. The "
                    "Discloser shall therefore be entitled to seek injunctive relief, specific performance and "
                    "any other equitable remedy, in addition to any other remedy available at law.",
                ]),
                ("6. Governing Law and Jurisdiction", [
                    "This Agreement shall be governed by and construed in accordance with the laws of the State "
                    "of New York, without regard to its conflict-of-laws principles. The parties submit to the "
                    "exclusive jurisdiction of the state and federal courts located in New York County, New York, "
                    "for the resolution of any controversy or claim arising under this Agreement.",
                ]),
                ("7. Miscellaneous", [
                    "This Agreement does not create any obligation to enter into a further agreement or "
                    "business relationship. It constitutes the entire understanding of the parties regarding "
                    "its subject matter and may be amended only in a writing signed by both parties.",
                    "Signed by Priya Raman, General Counsel, for Helix Biotech Corporation, and by Marcus Lee, "
                    "Chief Technology Officer, for Orbital Data Systems LLC.",
                ]),
            ],
        ],
    },
    {
        "file": "Software_License_Agreement_Quantia_Meridian.pdf",
        "title": "SOFTWARE LICENSE AGREEMENT",
        "intro": (
            "This Software License Agreement (the \"Agreement\") is entered into on 1 April 2026 by Quantia "
            "Software Inc., an Ontario corporation (the \"Licensor\"), and Meridian Health Partners LLP "
            "(the \"Licensee\"), for the licensing of the Quantia ClinicFlow scheduling platform "
            "(the \"Software\")."
        ),
        "pages": [
            [
                ("1. Grant of Licence", [
                    "Subject to the terms of this Agreement and payment of the applicable fees, the Licensor "
                    "grants the Licensee a non-exclusive, non-transferable, non-sublicensable licence to install "
                    "and use the Software for up to two hundred (200) named users solely for the Licensee's "
                    "internal operations.",
                    "The Licensee shall not copy, modify, rent, lease, distribute or create derivative works of "
                    "the Software, nor permit any third party to do so.",
                ]),
                ("2. Licence Fees", [
                    "The Licensee shall pay an annual licence fee of one hundred and twenty thousand Canadian "
                    "dollars (CAD 120,000), invoiced in advance at the start of each subscription year. Invoices "
                    "are due upon receipt and in any event no later than fifteen (15) days after the invoice "
                    "date. Fees are non-refundable.",
                    "The Licensor may increase the annual licence fee for each renewal year by up to seven "
                    "percent (7%) by notifying the Licensee before the renewal date. Overdue amounts bear "
                    "interest at two percent (2%) per month, and the Licensor may suspend access to the Software "
                    "if any amount is more than ten (10) days overdue.",
                ]),
                ("3. Subscription Term and Automatic Renewal", [
                    "The initial subscription term is one (1) year from the date of this Agreement. The "
                    "subscription shall automatically renew for additional one-year periods unless the Licensee "
                    "notifies the Licensor of its intention not to renew at least ninety (90) days before the "
                    "end of the current term.",
                ]),
            ],
            [
                ("4. Ownership and Intellectual Property", [
                    "The Software, documentation, and all copies, updates, enhancements and derivative works "
                    "thereof are and shall remain the exclusive property of the Licensor, including all patents, "
                    "copyrights, trade secrets and other intellectual property rights therein. No rights are "
                    "granted to the Licensee other than those expressly set out in this Agreement.",
                    "Any suggestions, feedback or improvement ideas provided by the Licensee regarding the "
                    "Software are hereby assigned to the Licensor, which may use them without restriction or "
                    "compensation.",
                ]),
                ("5. Confidential Information", [
                    "Each party shall protect the other party's confidential information, including the "
                    "Software's source code, pricing and patient-scheduling data, with reasonable security "
                    "measures and shall not disclose it to third parties without prior written consent. The "
                    "Licensee acknowledges that the Software embodies valuable trade secrets of the Licensor.",
                ]),
                ("6. Indemnity", [
                    "The Licensee shall indemnify, defend and hold harmless the Licensor and its officers, "
                    "directors and employees against all claims, liabilities, damages and expenses arising out "
                    "of or relating to the Licensee's use of the Software, any breach of this Agreement by the "
                    "Licensee, or any data submitted to the Software by the Licensee or its users.",
                ]),
            ],
            [
                ("7. Warranty Disclaimer and Limitation of Liability", [
                    "The Software is provided \"as is\" and the Licensor disclaims all warranties, express or "
                    "implied, including merchantability and fitness for a particular purpose.",
                    "In no event shall the Licensor be liable for any indirect, consequential, special or "
                    "punitive damages. The Licensor's total cumulative liability arising out of this Agreement "
                    "shall not exceed the licence fees paid by the Licensee during the three (3) months "
                    "immediately preceding the claim. The Licensee's liability under this Agreement is not "
                    "limited.",
                ]),
                ("8. Termination", [
                    "The Licensor may terminate this Agreement immediately upon written notice if the Licensee "
                    "breaches any provision of this Agreement or fails to pay any fee when due. The Licensee may "
                    "terminate this Agreement only at the end of a subscription term by giving the non-renewal "
                    "notice described in Section 3.",
                    "Upon termination, the Licensee shall immediately cease all use of the Software and delete "
                    "all copies. No fees paid shall be refunded upon termination for any reason.",
                ]),
                ("9. General Provisions", [
                    "The Licensee may not assign this Agreement without the Licensor's written consent. The "
                    "Licensor may assign this Agreement to any affiliate or successor. This Agreement is the "
                    "entire agreement between the parties regarding the Software.",
                    "Executed by Hannah Clarke, Chief Revenue Officer, Quantia Software Inc., and by "
                    "Dr. Samuel Ortiz, Managing Partner, Meridian Health Partners LLP.",
                ]),
            ],
        ],
    },
    {
        "file": "Consulting_Agreement_Atlas_Verdant.docx",
        "title": "INDEPENDENT CONSULTING AGREEMENT",
        "intro": (
            "This Independent Consulting Agreement (the \"Agreement\") is made effective 20 May 2026 between "
            "Verdant Energy Co., a Texas corporation (the \"Company\"), and Atlas Advisory LLC, a Texas limited "
            "liability company (the \"Consultant\"), for advisory services relating to the Company's grid-scale "
            "battery storage programme."
        ),
        "pages": [
            [
                ("1. Services", [
                    "The Consultant shall provide regulatory, market and technical advisory services as "
                    "reasonably requested by the Company (the \"Services\"). The Consultant is an independent "
                    "contractor and not an employee, partner or agent of the Company, and is solely responsible "
                    "for its own taxes, insurance and personnel.",
                ]),
                ("2. Compensation and Invoicing", [
                    "The Company shall compensate the Consultant at an hourly rate of one hundred and eighty "
                    "US dollars (USD 180) for time spent performing the Services, up to a maximum of USD 60,000 "
                    "per calendar quarter unless approved in writing by the Company.",
                    "The Consultant shall submit itemised monthly invoices with supporting timesheets. The "
                    "Company shall remit payment within forty-five (45) days of receiving a correct invoice. "
                    "Reasonable pre-approved travel expenses shall be reimbursed at cost.",
                ]),
            ],
            [
                ("3. Non-Disclosure", [
                    "The Consultant shall not, during or after the term of this Agreement, disclose to any person "
                    "or use for any purpose other than performing the Services any trade secrets, technical data, "
                    "financial information or other non-public information of the Company. This obligation "
                    "continues indefinitely for trade secrets and for four (4) years after termination for all "
                    "other information.",
                ]),
                ("4. Work Product and Inventions", [
                    "All reports, analyses, models, inventions and other materials prepared by the Consultant in "
                    "performing the Services (\"Work Product\") shall be works made for hire and the sole property "
                    "of the Company. To the extent any Work Product does not qualify as a work made for hire, the "
                    "Consultant hereby assigns to the Company all right, title and interest, including all "
                    "intellectual property rights, in that Work Product.",
                    "The Consultant retains ownership of its general methodologies and pre-existing tools and "
                    "grants the Company a perpetual licence to use any of them embedded in the Work Product.",
                ]),
            ],
            [
                ("5. Term and Termination", [
                    "This Agreement begins on the effective date and continues until 31 December 2026, unless "
                    "terminated earlier. Either party may terminate this Agreement for any reason by giving "
                    "fifteen (15) days' written notice to the other party. The Company may terminate immediately "
                    "if the Consultant breaches Section 3.",
                    "Upon termination, the Company shall pay the Consultant for Services performed up to the "
                    "termination date, and the Consultant shall deliver all Work Product to the Company.",
                ]),
                ("6. Limitation of Liability", [
                    "The Consultant's aggregate liability to the Company for any claim arising out of the "
                    "Services shall be limited to the total compensation paid to the Consultant under this "
                    "Agreement. Neither party shall be liable for lost profits or consequential damages.",
                ]),
                ("7. Dispute Resolution", [
                    "The parties shall attempt to resolve any dispute arising under this Agreement through "
                    "non-binding mediation administered in Houston, Texas, before initiating litigation. If "
                    "mediation fails within forty-five (45) days, either party may bring proceedings in the state "
                    "or federal courts of Harris County, Texas. This Agreement is governed by Texas law.",
                ]),
                ("8. Entire Agreement", [
                    "This Agreement is the entire agreement between the parties regarding the Services and "
                    "supersedes all prior discussions. Signed by Laura Bennett, Chief Operating Officer, Verdant "
                    "Energy Co., and by Thomas Reyes, Principal, Atlas Advisory LLC.",
                ]),
            ],
        ],
    },
]


def build_pdf(contract: dict, path: Path) -> None:
    styles = getSampleStyleSheet()
    title = ParagraphStyle("t", parent=styles["Title"], fontSize=16, spaceAfter=12)
    heading = ParagraphStyle("h", parent=styles["Heading3"], spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("b", parent=styles["BodyText"], fontSize=10.5, leading=14, spaceAfter=6)

    story = [Paragraph(contract["title"], title), Paragraph(contract["intro"], body), Spacer(1, 0.3 * cm)]
    for i, page in enumerate(contract["pages"]):
        if i:
            story.append(PageBreak())
        for heading_text, paragraphs in page:
            story.append(Paragraph(heading_text, heading))
            story.extend(Paragraph(p, body) for p in paragraphs)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(2 * cm, 1.2 * cm, f"{contract['title'].title()} - Confidential")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                      topMargin=2 * cm, bottomMargin=2 * cm,
                      title=contract["title"].title()).build(story, onFirstPage=footer, onLaterPages=footer)


def build_docx(contract: dict, path: Path) -> None:
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(contract["title"], level=0)
    doc.add_paragraph(contract["intro"])
    for i, page in enumerate(contract["pages"]):
        if i:
            # Explicit page breaks let the loader recover page numbers from the DOCX.
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        for heading_text, paragraphs in page:
            doc.add_heading(heading_text, level=2)
            for p in paragraphs:
                doc.add_paragraph(p)
    doc.save(str(path))


def main(output_dir: str = "contracts") -> list[Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    created = []
    for contract in CONTRACTS:
        path = out / contract["file"]
        (build_pdf if path.suffix == ".pdf" else build_docx)(contract, path)
        created.append(path)
        print(f"Created {path} ({path.stat().st_size / 1024:.1f} KB)")
    return created


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "contracts")
