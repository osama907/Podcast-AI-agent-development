import feedparser
import pdfplumber
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
import io, re

# ---------- CONFIG ----------
rss_url = "https://anchor.fm/s/f5bb8a78/podcast/rss"
input_pdf = r"C:\Users\PMYLS\Desktop\Gen-AI\Medical-Agent\podcost_project\podcast_transcripts\httpsanchorfmsf5bb8a78podcastrss.pdf"
output_pdf = "podcast_final.pdf"

# ---------- Helpers ----------
def clean_text(text: str) -> str:
    if not text:
        return ""
    # strip any HTML tags/entities that might appear in RSS fields
    text = re.sub(r"<.*?>", "", text)
    return text.strip()

def parse_episode_number(text: str) -> str | None:
    """
    Find episode number in a string like:
      'Episode Number: 61'    'EPISODE NUMBER 61'    'Episode: 61'
    Returns the digits as a string, or None if not found.
    """
    m = re.search(r"episode\s*(?:number)?\s*[:\-]?\s*(\d+)", text, flags=re.I)
    return m.group(1) if m else None

def draw_label_value(can, x, y, label, value, font_size=11, label_gap=100):
    """
    Draws 'Label: Value' with bold label and normal value.
    Returns the next y to continue writing.
    """
    can.setFont("Helvetica-Bold", font_size)
    can.drawString(x, y, f"{label}: ")
    can.setFont("Helvetica", font_size)
    can.drawString(x + label_gap, y, value)
    return y - font_size * 1.5

# ---------- STEP 1: Parse RSS feed into dict by episode number ----------
feed = feedparser.parse(rss_url)

episodes_by_num = {}
for idx, entry in enumerate(feed.entries, start=1):
    ep_num = entry.get("itunes_episode", idx)
    ep_num = str(ep_num)

    # Host (prefer dc:creator/author/itunes_author; clean & trim)
    raw_host = entry.get("dc_creator") or entry.get("author") or entry.get("itunes_author") or ""
    host = clean_text(raw_host)
    if " with " in host:
        host = host.split(" with ", 1)[-1].strip()
    if "-" in host:
        host = host.split("-", 1)[0].strip()
    if not host:
        host = "Unknown Host"

    # Guest (usually in the title after 'with' or after last '-')
    title = clean_text(entry.get("title", ""))
    guest = "Unknown Guest"
    tlow = title.lower()
    if " with " in tlow:
        guest = title[tlow.index(" with ") + 6:].strip()
    elif "-" in title:
        guest = title.split("-", 1)[-1].strip()
    if "-" in guest:
        guest = guest.split("-")[0].strip()
    if not guest:
        guest = "Unknown Guest"

    published = entry.get("published", "")

    episodes_by_num[ep_num] = {
        "episode": ep_num,
        "guest": guest,
        "host": host,
        "published": published,
    }

# ---------- STEP 2: Open PDF ----------
pdfplumber_doc = pdfplumber.open(input_pdf)
pypdf_reader = PdfReader(open(input_pdf, "rb"))
writer = PdfWriter()

# Keep track so we only write once per episode (first page that contains it)
processed_eps: set[str] = set()

# ---------- STEP 3: Process pages ----------
for i, page in enumerate(pypdf_reader.pages):
    media = page.mediabox
    page_width = float(media.width)
    page_height = float(media.height)

    pl_page = pdfplumber_doc.pages[i]
    lines = pl_page.extract_text_lines() or []
    page_text = pl_page.extract_text() or ""

    # Try to get the episode number from a dedicated "Episode Number" line first
    ep_number_on_page = None
    ep_line = None
    for line in lines:
        txt = (line.get("text") or "").strip()
        if not txt:
            continue
        # Prefer explicit "Episode Number" line
        if re.search(r"episode\s*number", txt, flags=re.I):
            ep_number_on_page = parse_episode_number(txt)
            ep_line = line
            break

    # Fallback: search anywhere in page text
    if not ep_number_on_page:
        ep_number_on_page = parse_episode_number(page_text)

    # If we found an episode number and haven't processed it yet, draw metadata
    if ep_number_on_page and ep_number_on_page in episodes_by_num and ep_number_on_page not in processed_eps:
        ep = episodes_by_num[ep_number_on_page]

        # Determine where to place the metadata:
        # If we have the "Episode Number" line geometry, place exactly there (this is right after the episode title).
        # Otherwise, place a bit below the largest/first long line (best-effort episode title heuristic).
        if ep_line:
            x = ep_line.get("x0", 50)
            y_top = ep_line.get("top", 120)               # pdfplumber's top (origin is top-left)
            y_cursor = page_height - y_top                # convert to reportlab's Y
            font_size = int(ep_line.get("size", 11) or 11)
        else:
            # Heuristic for title line
            x = 50
            font_size = 11
            y_cursor = page_height - 120
            for line in lines:
                txt = (line.get("text") or "").strip()
                if not txt:
                    continue
                if len(txt) > 15:  # likely a title-ish line
                    y_cursor = page_height - line.get("bottom", 140)
                    break

        # Prepare overlay canvas
        packet = io.BytesIO()
        can = canvas.Canvas(packet, pagesize=(page_width, page_height))

        # (Optional) white-out the original small metadata block if we detected its box
        # Draw a white rectangle from the starting point downward to clear old placeholders
        rect_height = font_size * 7.0
        can.setFillColorRGB(1, 1, 1)
        can.rect(x - 2, y_cursor - rect_height + font_size, page_width - x, rect_height, fill=1, stroke=0)

        # Draw updated metadata below the episode title area
        can.setFillColorRGB(0, 0, 0)

        y_cursor = draw_label_value(can, x, y_cursor, "Episode Number", ep["episode"], font_size=font_size)
        y_cursor = draw_label_value(can, x, y_cursor, "Guest", ep["guest"], font_size=font_size)
        y_cursor = draw_label_value(can, x, y_cursor, "Host", ep["host"], font_size=font_size)
        y_cursor = draw_label_value(can, x, y_cursor, "Published", ep["published"], font_size=font_size)

        # "Transcript:" label
        can.setFont("Helvetica-Bold", font_size)
        y_cursor -= font_size * 0.5
        can.drawString(x, y_cursor, "Transcript:")

        # Finish overlay page
        can.showPage()
        can.save()
        packet.seek(0)

        overlay_pdf = PdfReader(packet)
        overlay_page = overlay_pdf.pages[0]
        try:
            page.merge_page(overlay_page)  # PyPDF2 v3+
        except Exception:
            page.mergePage(overlay_page)

        processed_eps.add(ep_number_on_page)

    # Add (possibly modified) page to writer
    writer.add_page(page)

# ---------- STEP 4: Save ----------
with open(output_pdf, "wb") as f_out:
    writer.write(f_out)

pdfplumber_doc.close()
print("🎉 Done! Host/Guest pulled by episode number from RSS and inserted after the episode title →", output_pdf)
