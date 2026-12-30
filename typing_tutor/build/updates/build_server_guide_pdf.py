from pathlib import Path

def pdf_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )

def wrap_lines(lines, max_chars=86):
    out = []
    for raw in lines:
        if not raw:
            out.append(("body", ""))
            continue
        if raw.startswith("# "):
            out.append(("title", raw[2:]))
            continue
        if raw.startswith("## "):
            out.append(("h2", raw[3:]))
            continue
        if raw.startswith("$ "):
            out.append(("code", raw))
            continue
        words = raw.split(" ")
        cur = ""
        for w in words:
            candidate = f"{cur} {w}".strip()
            if len(candidate) <= max_chars:
                cur = candidate
            else:
                out.append(("body", cur))
                cur = w
        if cur:
            out.append(("body", cur))
    return out

content_lines = [
    "# TypeCraft LAN - Ubuntu 24.04 Server Setup Guide",
    "Architecture: Apache 2.4 reverse proxy -> systemd Python backend (127.0.0.1:8080)",
    "",
    "## 1. Project Directories & Permissions",
    "Place application files in /opt/typecraft_lan and grant www-data ownership for data/ and wallpapers/.",
    "$ sudo mkdir -p /opt/typecraft_lan/data /opt/typecraft_lan/wallpapers /opt/typecraft_lan/avatars",
    "$ sudo chown -R www-data:www-data /opt/typecraft_lan",
    "$ ls -ld /opt/typecraft_lan /opt/typecraft_lan/data /opt/typecraft_lan/wallpapers",
    "",
    "## 2. systemd Service for lan_server.py",
    "Create /etc/systemd/system/typecraft-lan.service with Restart=always and User=www-data.",
    "$ sudo systemctl daemon-reload && sudo systemctl enable --now typecraft-lan.service",
    "$ systemctl status typecraft-lan.service --no-pager",
    "$ curl -I http://127.0.0.1:8080/",
    "",
    "## 3. Apache Reverse Proxy Configuration",
    "Enable proxy, proxy_http, and headers; map /VirtualHost *:80 to http://127.0.0.1:8080/.",
    "$ sudo a2enmod proxy proxy_http headers",
    "$ sudo a2dissite 000-default.conf && sudo a2ensite typecraft-lan.conf",
    "$ sudo apache2ctl configtest && sudo systemctl reload apache2",
    "",
    "## 4. Firewall & LAN Verification",
    "Allow TCP port 80 from your LAN subnet only, then verify from a Windows lab workstation.",
    "$ sudo ufw allow from 192.168.1.0/24 to any port 80 proto tcp",
    "$ sudo ufw enable",
    "$ ip -4 addr show scope global | awk '/inet / {print $2}'",
]

wrapped = wrap_lines(content_lines)
page_capacity = 46
pages = [wrapped[i : i + page_capacity] for i in range(0, len(wrapped), page_capacity)]

objects = []
# 1: Catalog, 2: Pages
page_obj_ids = []
next_id = 3
page_streams = []

for page_idx, page in enumerate(pages, start=1):
    page_id = next_id
    content_id = next_id + 1
    next_id += 2
    page_obj_ids.append(page_id)

    ops = ["BT", "50 745 Td"]
    prev_y = 745
    first = True
    for kind, text in page:
        if kind == "title":
            font, size, lead = "/F2", 16, 24
        elif kind == "h2":
            font, size, lead = "/F2", 12, 20
        elif kind == "code":
            font, size, lead = "/F3", 9.5, 15
        else:
            font, size, lead = "/F1", 10.5, 16

        if not first:
            ops.append(f"0 -{lead} Td")
            prev_y -= lead
        first = False
        ops.append(f"{font} {size} Tf")
        ops.append(f"({pdf_escape(text)}) Tj")

    ops.append(f"0 -{max(24, prev_y - 60)} Td /F1 9 Tf (Page {page_idx} of {len(pages)} - TypeCraft LAN) Tj")
    ops.append("ET")
    stream_data = "\n".join(ops)

    objects.append((page_id, f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> /Contents {content_id} 0 R >>"))
    objects.append((content_id, f"<< /Length {len(stream_data.encode('latin-1', 'replace'))} >>\nstream\n{stream_data}\nendstream"))

font_objs = [
    (3, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
    (4, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"),
    (5, "<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"),
]

kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
all_objs = {
    1: "<< /Type /Catalog /Pages 2 0 R >>",
    2: f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_ids)} >>",
}
for fid, fdef in font_objs:
    all_objs[fid] = fdef
for oid, odef in objects:
    all_objs[oid] = odef

max_obj = max(all_objs.keys())
pdf = bytearray(b"%PDF-1.4\n")
offsets = {0: 0}

for oid in range(1, max_obj + 1):
    offsets[oid] = len(pdf)
    pdf.extend(f"{oid} 0 obj\n{all_objs[oid]}\nendobj\n".encode("latin-1", "replace"))

xref_pos = len(pdf)
pdf.extend(f"xref\n0 {max_obj + 1}\n".encode("ascii"))
pdf.extend(b"0000000000 65535 f \n")
for oid in range(1, max_obj + 1):
    pdf.extend(f"{offsets[oid]:010d} 00000 n \n".encode("ascii"))

pdf.extend(
    f"trailer\n<< /Size {max_obj + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
)

out_path = Path("TypeCraft_LAN_Ubuntu_Server_Setup.pdf")
out_path.write_bytes(pdf)
print(f"Wrote {out_path.resolve()} ({len(pdf)} bytes)")