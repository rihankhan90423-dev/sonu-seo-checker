import streamlit as st
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
import re
from collections import Counter

st.set_page_config(page_title="Free SEO Checker", page_icon="🔎", layout="centered")
st.title("🔎 Free SEO Checker")
st.caption("Website ka basic SEO audit — Hindi recommendations ke saath")

st.info("Yeh MVP public website ke HTML ko check karta hai. Google ranking ki guarantee nahi deta.")
url = st.text_input("Website URL daaliye", placeholder="https://example.com")
run = st.button("SEO Check Karein", type="primary", use_container_width=True)

def audit(target):
    if not target.startswith(("http://", "https://")):
        target = "https://" + target
    parsed = urlparse(target)
    if not parsed.netloc:
        raise ValueError("Sahi website URL daaliye.")
    headers = {"User-Agent": "Mozilla/5.0 (compatible; BasicSEOAudit/1.0)"}
    response = requests.get(target, headers=headers, timeout=20, allow_redirects=True)
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    desc_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    description = desc_tag.get("content", "").strip() if desc_tag else ""
    canonical_tag = soup.find("link", rel=lambda v: v and "canonical" in v)
    canonical = canonical_tag.get("href", "") if canonical_tag else ""
    h1s = [x.get_text(" ", strip=True) for x in soup.find_all("h1")]
    h2s = [x.get_text(" ", strip=True) for x in soup.find_all("h2")]
    imgs = soup.find_all("img")
    missing_alt = [im for im in imgs if not im.get("alt", "").strip()]
    links = soup.find_all("a", href=True)
    text = soup.get_text(" ", strip=True)
    words = len(re.findall(r"\b[\w'-]+\b", text))
    viewport = soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)})
    robots_meta = soup.find("meta", attrs={"name": re.compile("^(robots|googlebot)$", re.I)})
    robots_content = robots_meta.get("content", "") if robots_meta else ""
    https = response.url.startswith("https://")
    return {
        "response": response, "title": title, "description": description,
        "h1s": h1s, "h2s": h2s, "imgs": imgs, "missing_alt": missing_alt,
        "links": links, "words": words, "viewport": viewport,
        "canonical": canonical, "robots": robots_content, "https": https,
        "soup": soup, "text": text
    }

if run:
    if not url.strip():
        st.error("Pehle website URL daaliye.")
    else:
        try:
            with st.spinner("Website check ho rahi hai..."):
                d = audit(url.strip())
            r = d["response"]
            st.subheader("Audit Result")
            c1, c2, c3 = st.columns(3)
            c1.metric("HTTP Status", r.status_code)
            c2.metric("Page words", d["words"])
            c3.metric("Images", len(d["imgs"]))

            issues, good = [], []
            def check(ok, yes, no):
                (good if ok else issues).append(yes if ok else no)

            check(200 <= r.status_code < 400, "Website response sahi hai.", f"HTTP status {r.status_code} mila; server/URL check karein.")
            check(bool(d["https"]), "HTTPS secure connection use ho raha hai.", "HTTPS/SSL enable karein.")
            check(bool(d["title"]), "SEO title maujood hai.", "Page ke liye unique title tag add karein.")
            if d["title"]:
                check(30 <= len(d["title"]) <= 60, f"Title length {len(d['title'])} characters hai.", f"Title {len(d['title'])} characters ka hai; lagbhag 30–60 characters mein descriptive title rakhein.")
            check(bool(d["description"]), "Meta description maujood hai.", "150–160 characters ke aas-paas useful meta description add karein.")
            if d["description"]:
                check(120 <= len(d["description"]) <= 170, f"Description length {len(d['description'])} characters hai.", f"Description {len(d['description'])} characters ki hai; ise concise aur relevant banayein.")
            check(len(d["h1s"]) == 1, "Ek H1 heading mili.", f"{len(d['h1s'])} H1 headings mili; ek clear primary H1 rakhein.")
            check(bool(d["viewport"]), "Mobile viewport meta tag mila.", "Mobile-friendly viewport meta tag add karein.")
            check(len(d["missing_alt"]) == 0, "Sabhi images mein alt text hai.", f"{len(d['missing_alt'])} images mein alt text missing hai; meaningful alt text add karein.")
            check(bool(d["canonical"]), "Canonical URL tag mila.", "Duplicate URL confusion se bachne ke liye canonical tag review/add karein.")
            check("noindex" not in d["robots"].lower(), "Meta robots mein noindex nahi mila.", "Meta robots mein noindex hai; agar page Google mein dikhana hai to directive review karein.")
            check(d["words"] >= 300, "Page par 300+ words ka text mila.", f"Page par sirf {d['words']} words mile; zaroori user questions ka useful content add karein.")

            st.markdown("### ✅ Achhi cheezein")
            for x in good: st.success(x)
            st.markdown("### ⚠️ Sudhaar ki zaroorat")
            for x in issues: st.warning(x)
            st.markdown("### Page details")
            st.write("**Final URL:**", r.url)
            st.write("**Title:**", d["title"] or "Nahi mila")
            st.write("**Meta description:**", d["description"] or "Nahi mili")
            st.write("**H1:**", d["h1s"] or "Nahi mila")
            st.write("**H2 headings:**", d["h2s"][:15] or "Nahi mili")
            st.write("**Canonical:**", d["canonical"] or "Nahi mila")
            st.write("**Robots directive:**", d["robots"] or "Meta robots tag nahi mila")
            st.caption("Note: Yeh ek-page basic audit hai. Sitemap/crawl, backlinks, Core Web Vitals, Search Console data aur actual Google indexing alag se verify karne hote hain.")
        except requests.exceptions.RequestException as e:
            st.error(f"Website open nahi ho paayi: {e}")
        except Exception as e:
            st.error(f"Error: {e}")

st.divider()
st.caption("Free starter project • Phone ya computer par Streamlit environment mein run karein.")
