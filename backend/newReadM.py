# newReadM.py
import imaplib
from email import policy
from email.parser import BytesParser
import re
from bs4 import BeautifulSoup
import logging
from urllib.parse import urlparse, urlunparse

logging.basicConfig(
    filename='spam_detector.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)


def extract_headers(msg):
    return {"From": msg.get("From", ""), "Subject": msg.get("Subject", "")}


def clean_text(text):
    # Normalize spaces while preserving newlines.
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


def normalize_url(url):
    try:
        parsed = urlparse(url)
        # Lowercase scheme and netloc for consistency.
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        path = parsed.path  # Keep the case of the path (if needed)
        query = parsed.query
        fragment = parsed.fragment
        return urlunparse((scheme, netloc, path, '', query, fragment))
    except Exception as e:
        return url.lower().strip()


def extract_links(text):
    # Replace newlines with spaces to avoid split URLs.
    text = text.replace("\n", " ")
    # Use a refined regex: capture characters until encountering whitespace or <, >, " or '.
    links = re.findall(r'https?://[^\s<>"\']+', text)
    normalized_links = set()
    for link in links:
        # Remove trailing punctuation and whitespace, then normalize.
        cleaned = link.rstrip('.,;:!?').strip()
        norm = normalize_url(cleaned)
        normalized_links.add(norm)
    return normalized_links


def parse_email(raw_email, imap_username, imap_password):
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw_email)
        headers = extract_headers(msg)
        body = ""
        attach_count = 0
        unique_links = set()
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = part.get("Content-Disposition", "")
            # Count attachments if disposition indicates attachment or if a filename is present.
            if (disposition and "attachment" in disposition.lower()) or part.get_filename():
                attach_count += 1
                continue  # Skip attachments from further processing.
            if content_type == "text/plain" and "attachment" not in disposition.lower():
                text = part.get_payload(decode=True).decode(errors="ignore")
                unique_links.update(extract_links(text))
                if not body:
                    body = text
            elif content_type == "text/html" and "attachment" not in disposition.lower():
                html = part.get_payload(decode=True).decode(errors="ignore")
                soup = BeautifulSoup(html, "html.parser")
                text = soup.get_text()
                # Extract links from anchor tags as well.
                href_links = {
                    a.get('href').rstrip('.,;:!?').strip()
                    for a in soup.find_all('a', href=True)
                    if a.get('href', '').startswith(('http://', 'https://'))
                }
                normalized_href_links = {normalize_url(link) for link in href_links}
                text_links = extract_links(text)
                unique_links.update(normalized_href_links)
                unique_links.update(text_links - normalized_href_links)
                if not body:
                    body = text
        link_count = len(unique_links)
        body = clean_text(body)
        return headers, body, link_count, attach_count
    except Exception as e:
        logging.error(f"Error parsing email: {e}")
        return None, None, 0, 0


def get_email_data(imap_username, imap_password):
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(imap_username, imap_password)
        mail.select("INBOX")
        status, ids = mail.search(None, "UNSEEN")
        email_ids = ids[0].split()
        if not email_ids:
            logging.warning("No unseen emails found.")
            return []
        results = []
        for email_id in email_ids:
            status, data = mail.fetch(email_id, "(BODY.PEEK[])")
            if status == "OK":
                raw_email = data[0][1]
                headers, body, link_count, attachment_count = parse_email(raw_email, imap_username, imap_password)
                results.append({
                    'headers': headers,
                    'body': body,
                    'link_count': link_count,
                    'attachment_count': attachment_count,
                    'email_id': email_id.decode() if isinstance(email_id, bytes) else email_id
                })
            else:
                logging.error(f"Failed to fetch email {email_id}: {status}")
        mail.logout()
        return results
    except Exception as e:
        logging.error(f"Error processing emails: {e}")
        return []


def get_clean_body(imap_username, imap_password):
    email_data = get_email_data(imap_username, imap_password)
    clean_bodies = [email['body'] for email in email_data]
    return clean_bodies


def move_email_to_spam(email_id, imap_username, imap_password):
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(imap_username, imap_password)
        mail.select("INBOX")
        # Copy the email to the Spam folder.
        status, data = mail.copy(email_id, "[Gmail]/Spam")
        if status != "OK":
            logging.error(f"Failed to copy email {email_id} to Spam folder: {status}")
            return False
        # Mark the email in INBOX as deleted.
        mail.store(email_id, "+FLAGS", "\\Deleted")
        mail.expunge()
        mail.logout()
        return True
    except Exception as e:
        logging.error(f"Error moving email {email_id} to spam: {e}")
        return False
