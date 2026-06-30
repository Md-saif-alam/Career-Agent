from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

def generate_resume_pdf(profile: dict) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=50,
        leftMargin=50,
        topMargin=50,
        bottomMargin=50
    )

    story = []
    styles = getSampleStyleSheet()

    # Custom styling parameters
    title_style = ParagraphStyle(
        'NameHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor('#111827'),
        alignment=1  # Center
    )

    subtitle_style = ParagraphStyle(
        'RoleSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#4B5563'),
        alignment=1  # Center
    )

    contact_style = ParagraphStyle(
        'ContactDetails',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#6B7280'),
        alignment=1  # Center
    )

    section_title_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#1F2937'),
        spaceBefore=12,
        spaceAfter=3
    )

    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor('#374151')
    )

    job_header_left_style = ParagraphStyle(
        'JobHeaderLeft',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#111827')
    )

    job_header_right_style = ParagraphStyle(
        'JobHeaderRight',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=15,
        textColor=colors.HexColor('#4B5563'),
        alignment=2  # Right
    )

    project_tech_style = ParagraphStyle(
        'ProjectTech',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#4B5563')
    )

    link_style = ParagraphStyle(
        'LinkText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#2563EB')
    )

    personal = profile.get("personalInfo", {})
    name = personal.get("name", "Your Name")
    role_title = personal.get("title", "Professional Title")

    story.append(Paragraph(name, title_style))
    story.append(Paragraph(role_title, subtitle_style))
    story.append(Spacer(1, 4))

    # Contact details row
    contact_fields = [
        personal.get("email"),
        personal.get("phone"),
        personal.get("location"),
        personal.get("website"),
        personal.get("linkedin"),
        personal.get("github")
    ]
    contact_info = "  |  ".join([f for f in contact_fields if f])
    story.append(Paragraph(contact_info, contact_style))
    story.append(Spacer(1, 12))

    # Helper function to add standard sections with horizontal dividers
    def add_separator(title_text):
        story.append(Paragraph(title_text.upper(), section_title_style))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#D1D5DB'), spaceBefore=2, spaceAfter=8))

    # Summary
    career_goals = profile.get("careerGoals", {})
    summary = career_goals.get("summary") if career_goals else None
    if summary:
        add_separator("Professional Summary")
        story.append(Paragraph(summary, body_style))
        story.append(Spacer(1, 10))

    # Experience
    experience = profile.get("experience", [])
    if experience:
        add_separator("Work Experience")
        for exp in experience:
            role = exp.get("role", "")
            company = exp.get("company", "")
            start_date = exp.get("startDate", "")
            end_date = exp.get("endDate", "")
            date_str = f"{start_date} - {end_date}"

            # Table layout to push date to right boundary
            data = [[
                Paragraph(f"{role} - {company}", job_header_left_style),
                Paragraph(date_str, job_header_right_style)
            ]]
            t = Table(data, colWidths=[350, 140])
            t.setStyle(TableStyle([
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 0),
                ('TOPPADDING', (0,0), (-1,-1), 0),
                ('LEFTPADDING', (0,0), (-1,-1), 0),
                ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ]))
            story.append(t)
            story.append(Spacer(1, 3))

            desc = exp.get("description", "")
            if desc:
                story.append(Paragraph(desc, body_style))
                story.append(Spacer(1, 3))

            achievements = exp.get("achievements", [])
            for ach in achievements:
                story.append(Paragraph(f"&bull; {ach}", ParagraphStyle('Bullet', parent=body_style, leftIndent=15)))

            story.append(Spacer(1, 8))
        story.append(Spacer(1, 5))

    # Projects
    projects = profile.get("projects", [])
    if projects:
        add_separator("Projects")
        for proj in projects:
            title_text = proj.get("title", "")
            story.append(Paragraph(title_text, job_header_left_style))

            tech = proj.get("technologies", [])
            if tech:
                story.append(Paragraph(f"Technologies: {', '.join(tech)}", project_tech_style))

            story.append(Spacer(1, 3))
            desc = proj.get("description", "")
            if desc:
                story.append(Paragraph(desc, body_style))

            links = []
            github_link = proj.get("githubLink")
            live_link = proj.get("liveLink")
            if github_link:
                links.append(f"GitHub: {github_link}")
            if live_link:
                links.append(f"Live: {live_link}")
            if links:
                story.append(Spacer(1, 2))
                story.append(Paragraph("  |  ".join(links), link_style))

            story.append(Spacer(1, 8))
        story.append(Spacer(1, 5))

    # Education
    education = profile.get("education", [])
    if education:
        add_separator("Education")
        for edu in education:
            degree = edu.get("degree", "")
            field = edu.get("fieldOfStudy", "")
            school = edu.get("school", "")
            start_date = edu.get("startDate", "")
            end_date = edu.get("endDate", "")
            date_str = f"{start_date} - {end_date}"

            data = [[
                Paragraph(f"{degree} in {field}", job_header_left_style),
                Paragraph(date_str, job_header_right_style)
            ]]
            t = Table(data, colWidths=[350, 140])
            t.setStyle(TableStyle([
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 0),
                ('TOPPADDING', (0,0), (-1,-1), 0),
                ('LEFTPADDING', (0,0), (-1,-1), 0),
                ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ]))
            story.append(t)
            story.append(Paragraph(school, body_style))
            story.append(Spacer(1, 6))
        story.append(Spacer(1, 5))

    # Certifications
    certifications = profile.get("certifications", [])
    if certifications:
        add_separator("Certifications")
        for cert in certifications:
            name_text = cert.get("name", "")
            issuer = cert.get("issuer", "")
            date_text = cert.get("date", "")
            story.append(Paragraph(f"<b>{name_text}</b> - {issuer} ({date_text})", body_style))
            story.append(Spacer(1, 4))
        story.append(Spacer(1, 5))

    # Skills
    skills = profile.get("skills", [])
    if skills:
        add_separator("Skills")
        story.append(Paragraph(", ".join(skills), body_style))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
