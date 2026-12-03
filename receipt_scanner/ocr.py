import os
import re
import shutil
from decimal import Decimal

import cv2
import numpy as np
import pytesseract

tesseract_path = (
    os.environ.get("TESSERACT_CMD")
    or shutil.which("tesseract")
)

if not tesseract_path:
    windows_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    if os.path.isfile(windows_path):
        tesseract_path = windows_path

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path


ORIGINAL_PATTERN = re.compile(
    r"^\s*[^0-9]*(\d{9})\.?\s+(.+?)\s+([A-Z]{2})\s+\$?(\d+\.\d{2})$"
)

GENERAL_PATTERN = re.compile(
    r"^(.+?)\s+\$?(\d+\.\d{2})(?:\s+[A-Z])?$"
)

QUANTITY_PATTERN = re.compile(
    r"^(\d+(?:\.\d{1,3})?)\s*[xX×]{1,2}\s*(.+)$"
)

PRODUCT_ID_PATTERN = re.compile(
    r"^(\d{5,14})\s+(.+)$"
)

EXCLUDED_PATTERN = re.compile(
    r"\b(?:SUBTOTAL|TOTAL|TAX|CASH|CHANGE|"
    r"VISA|MASTERCARD|DEBIT|CREDIT|BALANCE|"
    r"PAYMENT|DISCOUNT|SAVINGS|COUPON|"
    r"TENDER|REFUND|APPROVAL|TRANSACTION|"
    r"AMOUNT DUE|SALES TAX|THANK YOU|"
    r"ITEMS SOLD|ITEM COUNT|GIFT CARD)\b",
    re.IGNORECASE
)


def parse_receipt_text(text):
    extracted_items = []

    for raw_line in text.splitlines():
        line = " ".join(raw_line.strip().split())

        if not line:
            continue

        if EXCLUDED_PATTERN.search(line):
            continue

        item_id = ""
        item_code = ""
        quantity = "1"
        unit = "pieces"

        original_match = ORIGINAL_PATTERN.match(line)

        if original_match:
            item_id = original_match.group(1)
            item_name = original_match.group(2)
            item_code = original_match.group(3)
            price = original_match.group(4)

        else:
            general_match = GENERAL_PATTERN.match(line)

            if not general_match:
                continue

            item_name = general_match.group(1)
            price = general_match.group(2)

            product_match = PRODUCT_ID_PATTERN.match(item_name)

            if product_match:
                item_id = product_match.group(1)
                item_name = product_match.group(2)

        quantity_match = QUANTITY_PATTERN.match(item_name)

        if quantity_match:
            quantity = quantity_match.group(1)
            item_name = quantity_match.group(2)

        item_name = item_name.strip(" .:-")

        if not item_name or len(item_name) > 200:
            continue

        if not any(character.isalpha() for character in item_name):
            continue

        if Decimal(quantity) <= 0:
            continue

        if EXCLUDED_PATTERN.search(item_name):
            continue

        extracted_items.append({
            "id": item_id,
            "name": item_name,
            "code": item_code,
            "price": price,
            "quantity": quantity,
            "unit": unit,
        })

    return extracted_items


def process_receipt(image_bytes):
    if not image_bytes:
        raise ValueError("The receipt image is empty.")

    image_array = np.frombuffer(
        image_bytes,
        dtype=np.uint8
    )

    frame = cv2.imdecode(
        image_array,
        cv2.IMREAD_COLOR
    )

    if frame is None:
        raise ValueError("Unable to read the receipt image.")

    height, width = frame.shape[:2]

    if height * width > 20000000:
        raise ValueError("The receipt image resolution is too large.")

    gray_frame = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2GRAY
    )

    scale = min(
        2.0,
        (20000000 / (height * width)) ** 0.5
    )

    resized_frame = cv2.resize(
        gray_frame,
        None,
        fx=scale,
        fy=scale,
        interpolation=cv2.INTER_CUBIC
    )

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    enhanced_frame = clahe.apply(resized_frame)

    text = pytesseract.image_to_string(
        enhanced_frame,
        lang="eng",
        config="--oem 3 --psm 6",
        timeout=30
    )

    clean_text = text.replace("\x0c", "").strip()

    return {
        "text": clean_text,
        "items": parse_receipt_text(clean_text),
    }