import io
import re
import socket
import ipaddress
from urllib.parse import urlparse, urljoin

import requests
import streamlit as st
from bs4 import BeautifulSoup
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

st.set_page_config(page_title="Sonu SEO Checker", page_icon="🔎", layout="wide")

# ---------- Styling ----------
st.markdown("""
<style>
.block-container {max-width: 1100px; padding-top: 2rem; padding-bottom: 3rem;}
.hero {padding: 1.4rem 1.5rem; border-radius: 18px; background: linear-gradient(120deg,#27131c,#6d2336); color: white; margin-bottom: 1rem;}
.hero h1 {color:white; margin:0; font-size:2.2rem;}
.hero p {color:#f8dfe7; margin:.4rem 0 0 0;}
.small-note {color:#777; font-size:.9rem;}
div[data-testid="stMetric"] {background:#f7f8fb; border:1px solid #e8eaf0; padding:14px; border-radius:14px;}
</style>
""", unsafe_allow_html=True)

lang = st.sidebar.selectbox("Language / भाषा", ["हिंदी", "English"])
hi = lang == "हिंदी"

def t(en, hindi):
    return hindi if hi else en

st.markdown("""
<div class="hero">
  <h1>🔎 Sonu SEO Checker</h1>
  <p>Professional website audit • Simple recommendations • PDF report</p>
</div>
""", unsafe_allow_html=True)

st.info(t(
    "This tool checks the publicly accessible HTML of one page. It does not guarantee Google rankings or measure real Core Web Vitals.",
    "यह टूल एक पेज के सार्वजनिक HTML की जाँच करता है। यह Google ranking की गारंटी या असली Core Web Vitals मापने का दावा नहीं करता।"
))

def validate_public_url(raw):
    raw = raw.strip()
    if not raw:
        raise ValueError(t("Please enter a website URL.", "कृपया वेबसाइट URL डालें।"))
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(t("Enter a valid http or https URL.", "सही http या https URL डालें।"))
    if parsed.username or parsed.password:
        raise ValueError(t("URLs containing usernames or passwords are not allowed.", "यूज़रनेम या पासवर्ड वाला URL स्वीकार नहीं है।"))
    host = parsed.hostname.lower()
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError(t("Local/private addresses cannot be checked.", "Local या private address की जाँच नहीं की जा सकती।"))
    try:
        infos = socket.getaddrinfo(host, None)
        ips = {ipaddress.ip_address(item[4][0]) for item in infos}
        if not ips or any(not ip.is_global for ip in ips):
            raise ValueError(t("Private or non-public network addresses are blocked.", "Private या non-public network address की अनुमति नहीं है।"))
    except socket.gaierror:
        raise ValueError(t("The website domain could not be found.", "वेबसाइट का domain नहीं मिला।"))
    return raw

def audit(raw_url):
    target = validate_public_url(raw_url)
    headers = {"User-Agent": "SonuSEOChecker/2.0 (+public-page-audit)"}
    response = requests.get(target, headers=headers, timeout=18, allow_redirects=True)
    response.raise_for_status()
    final_host = urlparse(response.url).hostname or ""
    # Check redirect destination too, to reduce accidental private-network access.
    try:
        final_ips = {ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(final_host, None)}
        if not final_ips or any(not ip.is_global for ip in final_ips):
            raise ValueError(t("Redirected to a non-public address; request blocked.", "URL एक non-public address पर redirect हुआ; request रोक दी गई।"))
    except socket.gaierror:
        raise ValueError(t("Redirect destination could not be verified.", "Redirect destination verify नहीं हो पाया।"))

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()

    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    description = desc_tag.get("content", "").strip() if desc_tag else ""
    h1s = [x.get_text(" ", strip=True) for x in soup.find_all("h1")]
    h2s = [x.get_text(" ", strip=True) for x in soup.find_all("h2")]
    images = soup.find_all("img")
    missing_alt = [img for img in images if not img.get("alt", "").strip()]
    links = soup.find_all("a", href=True)
    canonical_tag = soup.find("link", rel=lambda v: v and "canonical" in v)
    canonical = canonical_tag.get("href", "").strip() if canonical_tag else ""
    viewport = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    robots_tag = soup.find("meta", attrs={"name": re.compile(r"^(robots|googlebot)$", re.I)})
    robots = robots_tag.get("content", "").strip() if robots_tag else ""
    text = soup.get_text(" ", strip=True)
    words = len(re.findall(r"\b[\w'-]+\b", text))
    internal = []
    external = []
    base_host = urlparse(response.url).hostname
    for a in links:
        href = urljoin(response.url, a.get("href", ""))
        h = urlparse(href).hostname
        if h == base_host:
            internal.append(href)
        elif h:
            external.append(href)

    checks = []
    def add(name, ok, detail, weight):
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "weight": weight})

    add("Successful HTTP response", 200 <= response.status_code < 400, f"HTTP status: {response.status_code}", 10)
    add("HTTPS", response.url.startswith("https://"), "HTTPS is enabled" if response.url.startswith("https://") else "Use HTTPS for the page", 10)
    add("SEO title", bool(title), "Title found" if title else "Add a unique title tag", 10)
    add("Title length", 30 <= len(title) <= 60, f"{len(title)} characters; aim for roughly 30–60", 8)
    add("Meta description", bool(description), "Description found" if description else "Add a useful meta description", 10)
    add("Description length", 120 <= len(description) <= 170, f"{len(description)} characters; aim for roughly 120–170", 7)
    add("One clear H1", len(h1s) == 1, f"{len(h1s)} H1 heading(s) found; use one clear primary H1", 10)
    add("Mobile viewport", bool(viewport), "Viewport tag found" if viewport else "Add a mobile viewport meta tag", 8)
    add("Image alt text", len(missing_alt) == 0, f"{len(missing_alt)} image(s) missing alt text", 8)
    add("Canonical URL", bool(canonical), "Canonical tag found" if canonical else "Review/add a canonical URL", 6)
    add("Indexing directive", "noindex" not in robots.lower(), f"Robots: {robots or 'not specified'}", 6)
    add("Readable page content", words >= 300, f"{words} visible words found; add useful content where needed", 7)

    score = round(sum(c["weight"] for c in checks if c["ok"]) / sum(c["weight"] for c in checks) * 100)
    return {
        "response": response, "title": title, "description": description, "h1s": h1s,
        "h2s": h2s, "images": images, "missing_alt": missing_alt, "canonical": canonical,
        "robots": robots, "viewport": bool(viewport), "words": words, "checks": checks,
        "score": score, "internal_links": len(internal), "external_links": len(external),
        "final_url": response.url
    }

def make_pdf(data):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=18*mm, bottomMargin=18*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallGrey", parent=styles["BodyText"], textColor=colors.HexColor("#555555"), fontSize=8))
    story = [
        Paragraph("Sonu SEO Checker - Website Audit Report", styles["Title"]),
        Spacer(1, 5*mm),
        Paragraph("Website: " + data["final_url"], styles["BodyText"]),
        Paragraph("SEO Score: " + str(data["score"]) + "/100", styles["Heading2"]),
        Paragraph("HTTP Status: " + str(data["response"].status_code) + " | Visible words: " + str(data["words"]), styles["BodyText"]),
        Spacer(1, 4*mm),
        Paragraph("Audit checks", styles["Heading2"])
    ]
    rows = [["Check", "Result", "Details"]]
    for c in data["checks"]:
        rows.append([c["name"], "PASS" if c["ok"] else "NEEDS WORK", c["detail"]])
    table = Table(rows, colWidths=[43*mm, 28*mm, 105*mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#34202A")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#D8D8D8")),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F7F7F7")]),
        ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5),
        ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5)
    ]))
    story.extend([table, Spacer(1, 5*mm), Paragraph("Page details", styles["Heading2"])])
    for label, value in [
        ("Title", data["title"] or "Not found"),
        ("Meta description", data["description"] or "Not found"),
        ("H1 headings", " | ".join(data["h1s"]) or "Not found"),
        ("Canonical", data["canonical"] or "Not found"),
        ("Internal links", str(data["internal_links"])),
        ("External links", str(data["external_links"]))
    ]:
        story.append(Paragraph(f"<b>{label}:</b> {value}", styles["SmallGrey"]))
        story.append(Spacer(1, 2*mm))
    story.append(Spacer(1, 4*mm))
    story.append(Paragraph("Note: This is a single-page HTML audit, not a Google ranking prediction or a full technical SEO crawl.", styles["SmallGrey"]))
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()

with st.form("audit_form"):
    url = st.text_input(t("Website URL", "वेबसाइट URL"), placeholder="https://example.com")
    submitted = st.form_submit_button(t("Run SEO Audit", "SEO जाँच करें"), type="primary", use_container_width=True)

if submitted:
    try:
        with st.spinner(t("Checking the public webpage...", "वेबसाइट की जाँच हो रही है...")):
            result = audit(url)
        st.session_state["last_audit"] = result
    except requests.exceptions.Timeout:
        st.error(t("The website took too long to respond. Try again.", "वेबसाइट ने जवाब देने में बहुत समय लिया। दोबारा कोशिश करें।"))
    except requests.exceptions.RequestException as exc:
        st.error(t(f"Could not fetch the website: {exc}", f"वेबसाइट नहीं खुल पाई: {exc}"))
    except Exception as exc:
        st.error(str(exc))

data = st.session_state.get("last_audit")
if data:
    st.divider()
    st.subheader(t("SEO Audit Dashboard", "SEO ऑडिट डैशबोर्ड"))
    score = data["score"]
    if score >= 80:
        label = t("Good", "अच्छा")
    elif score >= 60:
        label = t("Needs improvement", "सुधार की जरूरत")
    else:
        label = t("Needs attention", "ध्यान देने की जरूरत")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(t("SEO Score", "SEO स्कोर"), f"{score}/100", label)
    c2.metric(t("HTTP Status", "HTTP स्टेटस"), data["response"].status_code)
    c3.metric(t("Visible words", "पेज के शब्द"), data["words"])
    c4.metric(t("Images", "इमेज"), len(data["images"]))
    st.progress(score / 100)
    st.caption(t("Score is a weighted checklist score, not a Google ranking score.", "यह चेकलिस्ट पर आधारित स्कोर है, Google ranking score नहीं।"))

    good = [x for x in data["checks"] if x["ok"]]
    issues = [x for x in data["checks"] if not x["ok"]]
    left, right = st.columns(2)
    with left:
        st.markdown("### ✅ " + t("Passed checks", "अच्छी बातें"))
        if good:
            for item in good:
                st.success(f"**{item['name']}** — {item['detail']}")
        else:
            st.info(t("No passed checks yet.", "अभी कोई जाँच पास नहीं हुई।"))
    with right:
        st.markdown("### ⚠️ " + t("Recommended improvements", "सुधार की जरूरत"))
        if issues:
            for item in issues:
                st.warning(f"**{item['name']}** — {item['detail']}")
        else:
            st.success(t("No issues found in this checklist.", "इस चेकलिस्ट में कोई समस्या नहीं मिली।"))

    with st.expander(t("Detailed page information", "पेज की विस्तृत जानकारी"), expanded=True):
        st.write("**Final URL:**", data["final_url"])
        st.write("**Title:**", data["title"] or t("Not found", "नहीं मिला"))
        st.write("**Meta description:**", data["description"] or t("Not found", "नहीं मिली"))
        st.write("**H1:**", data["h1s"] or t("Not found", "नहीं मिला"))
        st.write("**H2 headings:**", data["h2s"][:20] or t("Not found", "नहीं मिली"))
        st.write("**Canonical:**", data["canonical"] or t("Not found", "नहीं मिला"))
        st.write("**Robots directive:**", data["robots"] or t("Not specified", "नहीं दिया गया"))
        st.write("**Internal links:**", data["internal_links"])
        st.write("**External links:**", data["external_links"])
        st.write("**Images missing alt:**", len(data["missing_alt"]))

    pdf = make_pdf(data)
    st.download_button(
        label=t("⬇ Download PDF Report", "⬇ PDF रिपोर्ट डाउनलोड करें"),
        data=pdf,
        file_name="sonu-seo-audit-report.pdf",
        mime="application/pdf",
        use_container_width=True
    )

st.divider()
st.caption("Sonu SEO Checker • Version 2.0 • Built for practical, beginner-friendly website checks.")
st.caption(t(
    "Limitations: one-page HTML audit only. It does not crawl a whole site, test backlinks, access Search Console, or measure real-world page speed/Core Web Vitals.",
    "सीमाएँ: यह केवल एक पेज का HTML ऑडिट है। यह पूरी साइट crawl नहीं करता, backlinks या Search Console डेटा नहीं देखता और असली page speed/Core Web Vitals नहीं मापता।"
))
