from codecs import lookup
from email.message import Message


def declared_charset(response):
    header = Message()
    header["Content-Type"] = response.headers.get("Content-Type", "")
    return header.get_content_charset()


def decode_ris(response):
    # Requests assumes ISO-8859-1 for unlabeled text/*, including UTF-8 RIS.
    charset = declared_charset(response) or "utf-8"
    try:
        if lookup(charset).name == "utf-8":
            charset = "utf-8-sig"
        return response.content.decode(charset)
    except (LookupError, UnicodeError):
        return response.text
